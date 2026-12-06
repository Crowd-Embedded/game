package com.crowdlunch.client

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.TimeUnit

/** The Game State the backend reports for the Game Session this Player is in. */
enum class GamePhase { WAITING, COUNTDOWN, PLAYING, ENDED }

/** What has happened to *this* Player inside the running race. */
enum class PlayerStatus { RACING, FINISHED, ELIMINATED }

/** Whether the phone is attached to a Game Session. */
enum class Link { OFFLINE, CONNECTING, LIVE, LOST, IDLE }

enum class ProblemKind {
    NAME_MISSING,
    HOST_MISSING,
    UNREACHABLE,
    PERMISSION,
    FULL,
    IN_PROGRESS,
    EXPIRED,
    NAME_TAKEN,
    REFUSED,
}

enum class ProblemAction { NONE, SETTINGS, RETRY }

data class Problem(
    val kind: ProblemKind,
    val host: String? = null,
    val detail: String? = null,
    val action: ProblemAction = ProblemAction.NONE,
)

sealed interface Banner {
    data object FindingCode : Banner
    data class Joining(val code: String) : Banner
    data object WaitingForNext : Banner
    data object Reconnecting : Banner
    data object AwaitingPermission : Banner
}

data class PlayerUiState(
    val name: String = "",
    val host: String = "",
    val autoJoin: Boolean = true,
    val link: Link = Link.OFFLINE,
    val phase: GamePhase? = null,
    val me: PlayerStatus = PlayerStatus.RACING,
    val code: String? = null,
    val playerCount: Int? = null,
    val maxPlayers: Int? = null,
    val countdown: Int = 0,
    val powerups: Map<String, Int> = emptyMap(),
    val winnerName: String? = null,
    val nextRaceIn: Int = 0,
    val readyCount: Int = 0,
    val readySent: Boolean = false,
    val banner: Banner? = null,
    val problem: Problem? = null,
) {
    /** Landing is the whole screen until the phone is attached to a session. */
    val onLanding: Boolean get() = link == Link.OFFLINE

    /** Jump and Boost are only real while the socket is live and this Player can still race. */
    val canAct: Boolean
        get() = link == Link.LIVE &&
            phase == GamePhase.PLAYING &&
            me == PlayerStatus.RACING
}

class PlayerViewModel : ViewModel() {

    private val _state = MutableStateFlow(PlayerUiState())
    val state: StateFlow<PlayerUiState> = _state.asStateFlow()

    private val http = OkHttpClient.Builder()
        .connectTimeout(5, TimeUnit.SECONDS)
        .readTimeout(10, TimeUnit.SECONDS)
        .build()

    /** A WebSocket must not time out while the session is idle in WAITING. */
    private val realtime = http.newBuilder()
        .readTimeout(0, TimeUnit.MILLISECONDS)
        .pingInterval(20, TimeUnit.SECONDS)
        .build()

    private var job: Job? = null
    private var socket: WebSocket? = null

    /** The seat this phone holds; kept across a dropped socket so a retry resumes it. */
    private var clientId: String? = null
    private var seated = false

    fun onNameChange(value: String) = _state.update { it.copy(name = value, problem = null) }

    fun onHostChange(value: String) = _state.update { it.copy(host = value, problem = null) }

    fun onAutoJoinChange(value: Boolean) = _state.update { it.copy(autoJoin = value) }

    fun onPermissionPending() = _state.update {
        it.copy(problem = null, banner = Banner.AwaitingPermission)
    }

    fun onPermissionDenied() = _state.update {
        it.copy(
            banner = null,
            problem = Problem(
                kind = ProblemKind.PERMISSION,
                action = ProblemAction.SETTINGS,
            ),
        )
    }

    fun join() {
        val snapshot = _state.value
        if (job?.isActive == true) return

        if (snapshot.name.isBlank()) {
            _state.update { it.copy(problem = Problem(ProblemKind.NAME_MISSING)) }
            return
        }
        val host = normalizeHost(snapshot.host)
        if (host == null) {
            _state.update { it.copy(problem = Problem(ProblemKind.HOST_MISSING)) }
            return
        }

        job?.cancel()
        clientId = null
        seated = false
        _state.update {
            it.copy(
                link = Link.CONNECTING,
                phase = null,
                me = PlayerStatus.RACING,
                code = null,
                playerCount = null,
                maxPlayers = null,
                countdown = 0,
                powerups = emptyMap(),
                winnerName = null,
                nextRaceIn = 0,
                readyCount = 0,
                readySent = false,
                banner = Banner.FindingCode,
                problem = null,
            )
        }
        job = viewModelScope.launch { runSession(host, snapshot.name.trim()) }
    }

    fun stop() {
        job?.cancel()
        job = null
        clientId = null
        seated = false
        socket?.close(1000, "stop")
        socket = null
        _state.update {
            it.copy(
                link = Link.OFFLINE,
                phase = null,
                me = PlayerStatus.RACING,
                code = null,
                playerCount = null,
                countdown = 0,
                powerups = emptyMap(),
                winnerName = null,
                nextRaceIn = 0,
                readyCount = 0,
                readySent = false,
                banner = null,
                problem = null,
            )
        }
    }

    /**
     * Answer the next-race prompt on the seat this phone already holds. With
     * autojoin off this is the explicit extra action; after a release (the
     * result window closed first) it falls back to a fresh join.
     */
    fun playAgain() {
        val snapshot = _state.value
        if (seated && socket != null && snapshot.phase == GamePhase.ENDED) {
            _state.update { it.copy(readySent = true) }
            sendAction("play_again")
        } else {
            join()
        }
    }

    fun jump() = send("jump")

    fun laneLeft() = send("left")

    fun laneRight() = send("right")

    /**
     * Spend one charge of a carried powerup. The type string is both the key in
     * `world.players[].powerups` and the action the server expects.
     */
    fun usePowerup(type: String) {
        val snapshot = _state.value
        if (!snapshot.canAct || (snapshot.powerups[type] ?: 0) <= 0) return
        // Spend optimistically so a held thumb cannot double-send before the
        // next world snapshot arrives with the real count.
        _state.update { state ->
            val left = (state.powerups[type] ?: 0) - 1
            state.copy(
                powerups = if (left <= 0) {
                    state.powerups - type
                } else {
                    state.powerups + (type to left)
                },
            )
        }
        sendAction(type)
    }

    /**
     * The swipe-down shortcut: spend the powerup when exactly one type is carried.
     * With two types carried the gesture is ambiguous, so it does nothing and the
     * rail below the surface is the way to choose.
     */
    fun useOnlyPowerup() {
        _state.value.powerups.keys.singleOrNull()?.let { usePowerup(it) }
    }

    private fun send(action: String) {
        if (!_state.value.canAct) return
        sendAction(action)
    }

    private fun sendAction(action: String) {
        val payload = JSONObject().put("type", "action").put("action", action).toString()
        socket?.send(payload)
    }

    override fun onCleared() {
        job?.cancel()
        clientId = null
        seated = false
        socket?.close(1000, "cleared")
        socket = null
    }

    // ---- Session loop -----------------------------------------------------

    private sealed interface Outcome {
        /** The socket went away without the Game Lifecycle releasing the seat. */
        data object Dropped : Outcome

        /** The backend released the seat because the next-race prompt was missed. */
        data object Released : Outcome
    }

    private class SessionProblem(
        val problem: Problem,
        val retry: Boolean,
    ) : Exception(problem.kind.name)

    private suspend fun runSession(host: String, name: String) {
        var backoff = 800L
        while (currentCoroutineContext().isActive) {
            val outcome = try {
                playOnce(host, name)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (problem: SessionProblem) {
                if (!problem.retry) {
                    _state.update {
                        it.copy(link = Link.OFFLINE, banner = null, problem = problem.problem)
                    }
                    return
                }
                _state.update {
                    it.copy(
                        link = Link.CONNECTING,
                        banner = if (it.phase == GamePhase.ENDED) Banner.WaitingForNext else null,
                        problem = problem.problem,
                    )
                }
                delay(backoff)
                backoff = (backoff * 2).coerceAtMost(5_000)
                continue
            } catch (io: IOException) {
                _state.update {
                    it.copy(
                        link = if (it.phase == null) Link.CONNECTING else Link.LOST,
                        banner = if (it.phase == null) null else Banner.Reconnecting,
                        problem = Problem(ProblemKind.UNREACHABLE, host = host),
                    )
                }
                delay(backoff)
                backoff = (backoff * 2).coerceAtMost(5_000)
                continue
            }

            backoff = 800L
            when (outcome) {
                // The result window closed before this phone answered, so the
                // seat is gone. With autojoin on, start over on the next code;
                // otherwise wait for the Player to ask again.
                Outcome.Released -> {
                    clientId = null
                    seated = false
                    if (!_state.value.autoJoin) {
                        _state.update { it.copy(link = Link.IDLE, banner = null) }
                        return
                    }
                    _state.update { it.copy(banner = Banner.WaitingForNext) }
                    delay(1_200)
                }

                // A dropped socket may still own its seat; retry the join with
                // the same client_id so the colour and name come back.
                Outcome.Dropped -> {
                    _state.update {
                        it.copy(link = Link.LOST, banner = Banner.Reconnecting, problem = null)
                    }
                    delay(1_200)
                }
            }
        }
    }

    /**
     * Fetch the current Game Code, join, and stay attached across races until
     * the socket drops or the backend releases the seat.
     */
    private suspend fun playOnce(host: String, name: String): Outcome {
        _state.update {
            it.copy(
                link = Link.CONNECTING,
                banner = Banner.FindingCode,
                problem = null,
                me = PlayerStatus.RACING,
                powerups = emptyMap(),
                winnerName = null,
                countdown = 0,
                nextRaceIn = 0,
                readyCount = 0,
                readySent = false,
            )
        }

        val code = fetchCode(host)
        _state.update { it.copy(code = code, banner = Banner.Joining(code)) }

        val joined = joinGame(host, code, name, clientId)
        clientId = joined.clientId
        seated = true
        _state.update {
            it.copy(
                link = Link.LIVE,
                banner = null,
                problem = null,
                code = code,
                phase = phaseOf(joined.status),
                countdown = joined.timeRemaining,
            )
        }

        val outcome = CompletableDeferred<Outcome>()

        return coroutineScope {
            // countdown_started is sent once; the phone owns the ticking from
            // there. The result window's next-race countdown ticks the same way.
            val ticker = launch {
                while (isActive) {
                    delay(1_000)
                    _state.update { current ->
                        when {
                            current.phase == GamePhase.COUNTDOWN && current.countdown > 0 ->
                                current.copy(countdown = current.countdown - 1)
                            current.phase == GamePhase.ENDED && current.nextRaceIn > 0 ->
                                current.copy(nextRaceIn = current.nextRaceIn - 1)
                            else -> current
                        }
                    }
                }
            }

            val ws = realtime.newWebSocket(
                Request.Builder()
                    .url("ws://$host/api/v1/player/ws/${joined.clientId}")
                    .build(),
                listener(joined.clientId, outcome),
            )
            socket = ws
            try {
                outcome.await()
            } finally {
                ticker.cancel()
                socket = null
                ws.cancel()
            }
        }
    }

    private fun listener(playerId: String, outcome: CompletableDeferred<Outcome>) =
        object : WebSocketListener() {
            override fun onMessage(webSocket: WebSocket, text: String) {
                val message = runCatching { JSONObject(text) }.getOrNull() ?: return
                when (message.optString("type")) {
                    "state" -> readState(message)

                    "countdown_started" -> _state.update {
                        it.copy(
                            phase = GamePhase.COUNTDOWN,
                            countdown = message.optInt("time_remaining", 0),
                            banner = null,
                            problem = null,
                        )
                    }

                    "game_started" -> _state.update {
                        it.copy(phase = GamePhase.PLAYING, countdown = 0, banner = null, problem = null)
                    }

                    "player_joined" -> _state.update { current ->
                        val max = message.optInt("max_players", 0)
                        current.copy(
                            playerCount = message.optInt("player_count", current.playerCount ?: 0),
                            maxPlayers = if (max > 0) max else current.maxPlayers,
                        )
                    }

                    "player_eliminated" -> if (message.optString("player_id") == playerId) {
                        _state.update { it.copy(me = PlayerStatus.ELIMINATED) }
                    }

                    "game_ended" -> {
                        val winner = message.optJSONObject("winner")
                            ?.optString("name")
                            ?.takeIf { it.isNotBlank() }
                        _state.update {
                            it.copy(
                                phase = GamePhase.ENDED,
                                winnerName = winner,
                                countdown = 0,
                                powerups = emptyMap(),
                                nextRaceIn = message.optInt("next_race_in", 0),
                                readyCount = 0,
                                readySent = false,
                                banner = null,
                                problem = null,
                            )
                        }
                        // Autojoin answers the prompt now; with it off the
                        // Race again button calls playAgain().
                        if (_state.value.autoJoin) {
                            sendAction("play_again")
                            _state.update { it.copy(readySent = true) }
                        }
                    }

                    "next_race_ready" -> _state.update { current ->
                        current.copy(
                            readyCount = message.optInt("ready_count", 0),
                            playerCount = message.optInt(
                                "player_count",
                                current.playerCount ?: 0,
                            ),
                        )
                    }

                    "left" -> {
                        seated = false
                        clientId = null
                        outcome.complete(Outcome.Released)
                    }

                    "world" -> readWorld(message, playerId)
                }
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                outcome.complete(Outcome.Dropped)
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                outcome.complete(Outcome.Dropped)
            }
        }

    /**
     * `state` arrives on every attach, including the re-attach after a
     * rotation. A changed Game Code means a fresh Game Session, so the result
     * and the next-race prompt reset with it.
     */
    private fun readState(message: JSONObject) {
        val incoming = phaseOf(message.optString("state"))
        _state.update { current ->
            val code = message.optString("code").takeIf { it.isNotBlank() }
            val newSession = code != null && code != current.code
            current.copy(
                code = code ?: current.code,
                phase = incoming,
                playerCount = message.optInt("player_count", current.playerCount ?: 0),
                maxPlayers = message.optInt("max_players", current.maxPlayers ?: 0)
                    .takeIf { it > 0 } ?: current.maxPlayers,
                me = if (newSession) PlayerStatus.RACING else current.me,
                powerups = if (newSession) emptyMap() else current.powerups,
                winnerName = if (newSession) null else current.winnerName,
                countdown = if (newSession) 0 else current.countdown,
                nextRaceIn = if (newSession) 0 else current.nextRaceIn,
                readyCount = if (newSession) 0 else current.readyCount,
                readySent = if (newSession) false else current.readySent,
                banner = if (newSession || incoming == GamePhase.WAITING) null else current.banner,
                problem = null,
            )
        }
    }

    /** `world` is the only message that tells a Player about their own race. */
    private fun readWorld(message: JSONObject, clientId: String) {
        val players = message.optJSONArray("players") ?: return
        var status: PlayerStatus? = null
        var carried: Map<String, Int> = emptyMap()
        for (index in 0 until players.length()) {
            val player = players.optJSONObject(index) ?: continue
            if (player.optString("id") != clientId) continue
            status = when {
                player.optBoolean("finished") -> PlayerStatus.FINISHED
                player.optBoolean("eliminated") -> PlayerStatus.ELIMINATED
                else -> PlayerStatus.RACING
            }
            carried = powerupsOf(player.optJSONObject("powerups"))
        }
        val resolved = status ?: return
        _state.update {
            it.copy(
                me = resolved,
                powerups = carried,
                playerCount = players.length(),
            )
        }
    }

    /** `powerups` is `{type: count}`; carry every type, not just the ones we know. */
    private fun powerupsOf(json: JSONObject?): Map<String, Int> {
        if (json == null) return emptyMap()
        val carried = mutableMapOf<String, Int>()
        for (type in json.keys()) {
            val count = json.optInt(type, 0)
            if (count > 0) carried[type] = count
        }
        return carried
    }

    // ---- HTTP -------------------------------------------------------------

    private class Joined(
        val clientId: String,
        val status: String,
        val timeRemaining: Int,
    )

    private suspend fun fetchCode(host: String): String = withContext(Dispatchers.IO) {
        val request = Request.Builder().url("http://$host/api/v1/code").build()
        http.newCall(request).execute().use { response ->
            if (!response.isSuccessful) throw IOException("code ${response.code}")
            val body = response.body?.string().orEmpty()
            runCatching { JSONObject(body).getString("code") }
                .getOrElse { throw IOException("malformed code response") }
        }
    }

    private suspend fun joinGame(
        host: String,
        code: String,
        name: String,
        resumeId: String?,
    ): Joined = withContext(Dispatchers.IO) {
        val payload = JSONObject().put("code", code).put("name", name)
        if (resumeId != null) payload.put("client_id", resumeId)
        val request = Request.Builder()
            .url("http://$host/api/v1/player/join")
            .post(payload.toString().toRequestBody("application/json; charset=utf-8".toMediaType()))
            .build()
        http.newCall(request).execute().use { response ->
            val body = response.body?.string().orEmpty()
            if (!response.isSuccessful) throw refusal(response.code, body)
            val json = runCatching { JSONObject(body) }
                .getOrElse { throw IOException("malformed join response") }
            Joined(
                clientId = json.optString("client_id"),
                status = json.optString("status", "waiting"),
                timeRemaining = json.optInt("time_remaining", 0),
            )
        }
    }

    /**
     * The backend refuses a join for reasons that are normal during a lunch
     * break, so each one gets copy that names the situation and the recovery
     * instead of surfacing a status code.
     */
    private fun refusal(code: Int, body: String): SessionProblem {
        val detail = runCatching { JSONObject(body).optString("detail") }
            .getOrDefault("")
            .lowercase()
        val autoJoin = _state.value.autoJoin
        return when {
            detail.contains("full") -> SessionProblem(
                Problem(ProblemKind.FULL, action = ProblemAction.RETRY),
                retry = autoJoin,
            )

            detail.contains("progress") || detail.contains("ended") -> SessionProblem(
                Problem(ProblemKind.IN_PROGRESS, action = ProblemAction.RETRY),
                retry = autoJoin,
            )

            detail.contains("expired") || detail.contains("invalid") -> SessionProblem(
                Problem(ProblemKind.EXPIRED, action = ProblemAction.RETRY),
                retry = true,
            )

            // The name is the Player's own choice, so a refusal waits for them
            // rather than retrying the same name on a backoff loop.
            detail.contains("taken") -> SessionProblem(
                Problem(ProblemKind.NAME_TAKEN),
                retry = false,
            )

            else -> SessionProblem(
                Problem(ProblemKind.REFUSED, detail = "HTTP $code"),
                retry = autoJoin,
            )
        }
    }
}

/**
 * Accepts what people actually type: a bare IP, a hostname, a host with a port,
 * or a URL pasted out of a chat message. Returns `host:port` or null.
 */
internal fun normalizeHost(raw: String): String? {
    var host = raw.trim()
    listOf("http://", "https://", "ws://", "wss://").forEach { scheme ->
        if (host.startsWith(scheme, ignoreCase = true)) host = host.removePrefix(scheme)
    }
    host = host.trimEnd('/').substringBefore('/')
    if (host.isBlank()) return null
    val port = host.substringAfterLast(':', "")
    val hasPort = port.isNotEmpty() && port.all { it.isDigit() }
    return if (hasPort) host else "$host:8000"
}

private fun phaseOf(status: String): GamePhase = when (status.lowercase()) {
    "countdown" -> GamePhase.COUNTDOWN
    "playing" -> GamePhase.PLAYING
    "ended" -> GamePhase.ENDED
    else -> GamePhase.WAITING
}
