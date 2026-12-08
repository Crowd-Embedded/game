package com.crowdlunch.client

import org.json.JSONObject

/**
 * One message from the backend's Player socket, already typed. [decode] is the
 * only place that knows the wire names; the view model reacts to these events
 * and keeps the socket, HTTP and retry policy.
 */
sealed interface SessionEvent {
    data class State(
        val code: String?,
        val phase: GamePhase,
        val playerCount: Int?,
        val maxPlayers: Int?,
    ) : SessionEvent

    data class Countdown(val timeRemaining: Int) : SessionEvent

    data object GameStarted : SessionEvent

    data class PlayerJoined(
        val playerCount: Int?,
        val maxPlayers: Int?,
    ) : SessionEvent

    data class PlayerEliminated(val playerId: String) : SessionEvent

    data class GameEnded(
        val winnerName: String?,
        val nextRaceIn: Int,
    ) : SessionEvent

    data class NextRaceReady(
        val readyCount: Int,
        val playerCount: Int?,
    ) : SessionEvent

    data object Left : SessionEvent

    /** One entry per Player in `world.players`; [reduce] picks this phone's entry. */
    data class World(val players: List<WorldPlayer>) : SessionEvent
}

/** A Player as `world` reports them: identity, race status and carried powerups. */
data class WorldPlayer(
    val id: String,
    val status: PlayerStatus,
    val powerups: Map<String, Int>,
)

/**
 * Typed decode of every Player-socket message. Returns null for text that is not
 * JSON, has no known `type`, or a shape the protocol cannot use, so callers can
 * ignore it exactly as they used to.
 */
fun decode(text: String): SessionEvent? {
    val message = runCatching { JSONObject(text) }.getOrNull() ?: return null
    return when (message.optString("type")) {
        "state" -> SessionEvent.State(
            code = message.optString("code").takeIf { it.isNotBlank() },
            phase = phaseOf(message.optString("state")),
            playerCount = message.optCount("player_count"),
            maxPlayers = message.optCount("max_players")?.takeIf { it > 0 },
        )

        "countdown_started" -> SessionEvent.Countdown(
            timeRemaining = message.optInt("time_remaining", 0),
        )

        "game_started" -> SessionEvent.GameStarted

        "player_joined" -> SessionEvent.PlayerJoined(
            playerCount = message.optCount("player_count"),
            maxPlayers = message.optCount("max_players")?.takeIf { it > 0 },
        )

        "player_eliminated" -> SessionEvent.PlayerEliminated(
            playerId = message.optString("player_id"),
        )

        "game_ended" -> SessionEvent.GameEnded(
            winnerName = message.optJSONObject("winner")
                ?.optString("name")
                ?.takeIf { it.isNotBlank() },
            nextRaceIn = message.optInt("next_race_in", 0),
        )

        "next_race_ready" -> SessionEvent.NextRaceReady(
            readyCount = message.optInt("ready_count", 0),
            playerCount = message.optCount("player_count"),
        )

        "left" -> SessionEvent.Left

        "world" -> worldOf(message) ?: return null

        else -> null
    }
}

/**
 * Apply one event to the UI state. Phase transitions and the new-Game-Code
 * reset live here, and this Player's own outcomes come only from `world` and
 * `player_eliminated`.
 */
fun PlayerUiState.reduce(event: SessionEvent, playerId: String): PlayerUiState = when (event) {
    is SessionEvent.State -> {
        val newSession = event.code != null && event.code != code
        copy(
            code = event.code ?: code,
            phase = event.phase,
            playerCount = event.playerCount ?: playerCount ?: 0,
            maxPlayers = event.maxPlayers ?: maxPlayers,
            me = if (newSession) PlayerStatus.RACING else me,
            powerups = if (newSession) emptyMap() else powerups,
            winnerName = if (newSession) null else winnerName,
            countdown = if (newSession) 0 else countdown,
            nextRaceIn = if (newSession) 0 else nextRaceIn,
            readyCount = if (newSession) 0 else readyCount,
            readySent = if (newSession) false else readySent,
            banner = if (newSession || event.phase == GamePhase.WAITING) null else banner,
            problem = null,
        )
    }

    is SessionEvent.Countdown -> copy(
        phase = GamePhase.COUNTDOWN,
        countdown = event.timeRemaining,
        banner = null,
        problem = null,
    )

    SessionEvent.GameStarted -> copy(
        phase = GamePhase.PLAYING,
        countdown = 0,
        banner = null,
        problem = null,
    )

    is SessionEvent.PlayerJoined -> copy(
        playerCount = event.playerCount ?: playerCount ?: 0,
        maxPlayers = event.maxPlayers ?: maxPlayers,
    )

    is SessionEvent.PlayerEliminated ->
        if (event.playerId == playerId) copy(me = PlayerStatus.ELIMINATED) else this

    is SessionEvent.GameEnded -> copy(
        phase = GamePhase.ENDED,
        winnerName = event.winnerName,
        countdown = 0,
        powerups = emptyMap(),
        nextRaceIn = event.nextRaceIn,
        readyCount = 0,
        readySent = false,
        banner = null,
        problem = null,
    )

    is SessionEvent.NextRaceReady -> copy(
        readyCount = event.readyCount,
        playerCount = event.playerCount ?: playerCount ?: 0,
    )

    SessionEvent.Left -> this

    is SessionEvent.World -> {
        val mine = event.players.firstOrNull { it.id == playerId }
        if (mine == null) {
            this
        } else {
            copy(
                me = mine.status,
                powerups = mine.powerups,
                playerCount = event.players.size,
            )
        }
    }
}

/**
 * The one reset for join/stop/playOnce. The Player's own choices survive; every
 * field that describes a race does not.
 */
fun PlayerUiState.resetFor(
    link: Link,
    banner: Banner? = null,
    problem: Problem? = null,
): PlayerUiState = copy(
    link = link,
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
    banner = banner,
    problem = problem,
)

/** `world.players` is the only place the phone learns its own race status. */
private fun worldOf(message: JSONObject): SessionEvent.World? {
    val array = message.optJSONArray("players") ?: return null
    val players = buildList {
        for (index in 0 until array.length()) {
            val player = array.optJSONObject(index) ?: continue
            add(
                WorldPlayer(
                    id = player.optString("id"),
                    status = when {
                        player.optBoolean("finished") -> PlayerStatus.FINISHED
                        player.optBoolean("eliminated") -> PlayerStatus.ELIMINATED
                        else -> PlayerStatus.RACING
                    },
                    powerups = powerupsOf(player.optJSONObject("powerups")),
                ),
            )
        }
    }
    return SessionEvent.World(players)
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

/** An integer field, or null when the message omits it. */
private fun JSONObject.optCount(name: String): Int? =
    if (has(name)) optInt(name, 0) else null

internal fun phaseOf(status: String): GamePhase = when (status.lowercase()) {
    "countdown" -> GamePhase.COUNTDOWN
    "playing" -> GamePhase.PLAYING
    "ended" -> GamePhase.ENDED
    else -> GamePhase.WAITING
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
