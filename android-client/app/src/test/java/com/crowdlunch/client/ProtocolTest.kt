package com.crowdlunch.client

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ProtocolTest {

    // ---- decode -----------------------------------------------------------

    @Test
    fun `decodes state with code, phase, counts`() {
        val event = decode(
            """{"type":"state","code":"AB12","state":"playing","player_count":3,"max_players":8}""",
        ) as SessionEvent.State

        assertEquals("AB12", event.code)
        assertEquals(GamePhase.PLAYING, event.phase)
        assertEquals(3, event.playerCount)
        assertEquals(8, event.maxPlayers)
    }

    @Test
    fun `decodes state without a code as waiting`() {
        val event = decode("""{"type":"state","state":"countdown"}""") as SessionEvent.State

        assertNull(event.code)
        assertEquals(GamePhase.COUNTDOWN, event.phase)
        assertNull(event.playerCount)
        assertNull(event.maxPlayers)
    }

    @Test
    fun `decodes countdown_started`() {
        val event = decode("""{"type":"countdown_started","time_remaining":5}""")
            as SessionEvent.Countdown

        assertEquals(5, event.timeRemaining)
    }

    @Test
    fun `decodes game_started`() {
        assertEquals(SessionEvent.GameStarted, decode("""{"type":"game_started"}"""))
    }

    @Test
    fun `decodes player_joined counts`() {
        val event = decode("""{"type":"player_joined","player_count":4,"max_players":10}""")
            as SessionEvent.PlayerJoined

        assertEquals(4, event.playerCount)
        assertEquals(10, event.maxPlayers)
    }

    @Test
    fun `decodes player_eliminated`() {
        val event = decode("""{"type":"player_eliminated","player_id":"p7"}""")
            as SessionEvent.PlayerEliminated

        assertEquals("p7", event.playerId)
    }

    @Test
    fun `decodes game_ended winner and next-race countdown`() {
        val event = decode(
            """{"type":"game_ended","winner":{"name":"Ada"},"next_race_in":9}""",
        ) as SessionEvent.GameEnded

        assertEquals("Ada", event.winnerName)
        assertEquals(9, event.nextRaceIn)
    }

    @Test
    fun `decodes game_ended without a winner`() {
        val event = decode("""{"type":"game_ended","winner":null,"next_race_in":3}""")
            as SessionEvent.GameEnded

        assertNull(event.winnerName)
        assertEquals(3, event.nextRaceIn)
    }

    @Test
    fun `decodes next_race_ready counts`() {
        val event = decode("""{"type":"next_race_ready","ready_count":2,"player_count":6}""")
            as SessionEvent.NextRaceReady

        assertEquals(2, event.readyCount)
        assertEquals(6, event.playerCount)
    }

    @Test
    fun `decodes left`() {
        assertEquals(SessionEvent.Left, decode("""{"type":"left"}"""))
    }

    @Test
    fun `decodes world players, status and carried powerups`() {
        val event = decode(
            """{"type":"world","players":[
                {"id":"me","finished":false,"eliminated":false,
                 "powerups":{"boost":2,"jump":0,"shield":1}},
                {"id":"other","finished":true,"eliminated":false,"powerups":{}},
                {"id":"gone","finished":false,"eliminated":true,"powerups":{}}
            ]}""",
        ) as SessionEvent.World

        assertEquals(3, event.players.size)
        assertEquals(
            WorldPlayer("me", PlayerStatus.RACING, mapOf("boost" to 2, "shield" to 1)),
            event.players[0],
        )
        assertEquals(PlayerStatus.FINISHED, event.players[1].status)
        assertEquals(PlayerStatus.ELIMINATED, event.players[2].status)
    }

    @Test
    fun `unknown message decodes to null`() {
        assertNull(decode("""{"type":"mystery"}"""))
    }

    @Test
    fun `malformed text decodes to null`() {
        assertNull(decode("not json"))
        assertNull(decode("""{"no_type":true}"""))
        assertNull(decode("""{"type":"world"}"""))
    }

    // ---- reduce -----------------------------------------------------------

    @Test
    fun `a new game code resets every race field`() {
        val before = raceState()
        val after = before.reduce(
            SessionEvent.State("NEW2", GamePhase.WAITING, 1, 8),
            playerId = "me",
        )

        assertEquals("NEW2", after.code)
        assertEquals(GamePhase.WAITING, after.phase)
        assertEquals(PlayerStatus.RACING, after.me)
        assertEquals(emptyMap<String, Int>(), after.powerups)
        assertNull(after.winnerName)
        assertEquals(0, after.countdown)
        assertEquals(0, after.nextRaceIn)
        assertEquals(0, after.readyCount)
        assertEquals(false, after.readySent)
        assertNull(after.banner)
        // The Player's own identity stays.
        assertEquals("Kim", after.name)
        assertEquals("10.0.0.5:8000", after.host)
        assertEquals(false, after.autoJoin)
    }

    @Test
    fun `the same game code keeps the race fields`() {
        val before = raceState()
        val after = before.reduce(
            SessionEvent.State("OLD1", GamePhase.ENDED, 4, 8),
            playerId = "me",
        )

        assertEquals(PlayerStatus.ELIMINATED, after.me)
        assertEquals(mapOf("boost" to 1), after.powerups)
        assertEquals("Ada", after.winnerName)
        assertEquals(3, after.countdown)
        assertEquals(7, after.nextRaceIn)
        assertEquals(2, after.readyCount)
        assertEquals(true, after.readySent)
        assertEquals(Banner.WaitingForNext, after.banner)
    }

    @Test
    fun `waiting clears the banner even without a new code`() {
        val before = PlayerUiState(code = "OLD1", banner = Banner.FindingCode)
        val after = before.reduce(SessionEvent.State("OLD1", GamePhase.WAITING, 2, 8), "me")

        assertNull(after.banner)
    }

    @Test
    fun `state carries the player count and max through`() {
        val after = PlayerUiState(playerCount = 2, maxPlayers = 6)
            .reduce(SessionEvent.State("X", GamePhase.PLAYING, null, null), "me")

        assertEquals(2, after.playerCount)
        assertEquals(6, after.maxPlayers)
    }

    @Test
    fun `countdown starts the phase and sets the clock`() {
        val after = PlayerUiState(problem = Problem(ProblemKind.UNREACHABLE))
            .reduce(SessionEvent.Countdown(5), "me")

        assertEquals(GamePhase.COUNTDOWN, after.phase)
        assertEquals(5, after.countdown)
        assertNull(after.banner)
        assertNull(after.problem)
    }

    @Test
    fun `game_started begins play and clears the clock`() {
        val after = PlayerUiState(phase = GamePhase.COUNTDOWN, countdown = 3)
            .reduce(SessionEvent.GameStarted, "me")

        assertEquals(GamePhase.PLAYING, after.phase)
        assertEquals(0, after.countdown)
    }

    @Test
    fun `player_joined advances the lobby counts`() {
        val after = PlayerUiState(playerCount = 2, maxPlayers = 8)
            .reduce(SessionEvent.PlayerJoined(3, null), "me")

        assertEquals(3, after.playerCount)
        assertEquals(8, after.maxPlayers)
    }

    @Test
    fun `game_ended shows the result and clears the race`() {
        val after = PlayerUiState(
            phase = GamePhase.PLAYING,
            powerups = mapOf("boost" to 1),
            readySent = true,
        ).reduce(SessionEvent.GameEnded("Ada", 9), "me")

        assertEquals(GamePhase.ENDED, after.phase)
        assertEquals("Ada", after.winnerName)
        assertEquals(9, after.nextRaceIn)
        assertEquals(0, after.countdown)
        assertEquals(emptyMap<String, Int>(), after.powerups)
        assertEquals(0, after.readyCount)
        assertEquals(false, after.readySent)
        assertNull(after.banner)
    }

    @Test
    fun `next_race_ready updates the ready count`() {
        val after = PlayerUiState(playerCount = 2)
            .reduce(SessionEvent.NextRaceReady(3, 5), "me")

        assertEquals(3, after.readyCount)
        assertEquals(5, after.playerCount)
    }

    @Test
    fun `world sets this players status, powerups and the player count`() {
        val after = PlayerUiState(playerCount = 9)
            .reduce(
                SessionEvent.World(
                    listOf(
                        WorldPlayer("me", PlayerStatus.FINISHED, mapOf("boost" to 2)),
                        WorldPlayer("other", PlayerStatus.ELIMINATED, emptyMap()),
                    ),
                ),
                "me",
            )

        assertEquals(PlayerStatus.FINISHED, after.me)
        assertEquals(mapOf("boost" to 2), after.powerups)
        assertEquals(2, after.playerCount)
    }

    @Test
    fun `world without this player changes nothing`() {
        val before = PlayerUiState(playerCount = 4, me = PlayerStatus.RACING)
        val after = before.reduce(
            SessionEvent.World(listOf(WorldPlayer("other", PlayerStatus.ELIMINATED, emptyMap()))),
            "me",
        )

        assertEquals(before, after)
    }

    @Test
    fun `player_eliminated only lands on this player`() {
        val before = PlayerUiState(me = PlayerStatus.RACING)

        assertEquals(before, before.reduce(SessionEvent.PlayerEliminated("other"), "me"))
        assertEquals(
            PlayerStatus.ELIMINATED,
            before.reduce(SessionEvent.PlayerEliminated("me"), "me").me,
        )
    }

    @Test
    fun `left leaves the ui state alone`() {
        val before = PlayerUiState(code = "AB12", phase = GamePhase.ENDED)

        assertEquals(before, before.reduce(SessionEvent.Left, "me"))
    }

    // ---- resetFor ---------------------------------------------------------

    @Test
    fun `resetFor keeps identity and clears the race`() {
        val after = raceState().resetFor(Link.CONNECTING, Banner.FindingCode)

        assertEquals(Link.CONNECTING, after.link)
        assertEquals(Banner.FindingCode, after.banner)
        assertNull(after.problem)
        assertNull(after.phase)
        assertEquals(PlayerStatus.RACING, after.me)
        assertNull(after.code)
        assertNull(after.playerCount)
        assertNull(after.maxPlayers)
        assertEquals(0, after.countdown)
        assertEquals(emptyMap<String, Int>(), after.powerups)
        assertNull(after.winnerName)
        assertEquals(0, after.nextRaceIn)
        assertEquals(0, after.readyCount)
        assertEquals(false, after.readySent)
        // The Player's own identity stays.
        assertEquals("Kim", after.name)
        assertEquals("10.0.0.5:8000", after.host)
        assertEquals(false, after.autoJoin)
    }

    @Test
    fun `resetFor defaults to no banner and no problem`() {
        val after = PlayerUiState(banner = Banner.Reconnecting)
            .resetFor(Link.IDLE)

        assertNull(after.banner)
        assertNull(after.problem)
    }

    // ---- normalizeHost ----------------------------------------------------

    @Test
    fun `normalizeHost assumes port 8000 for a bare host`() {
        assertEquals("example.com:8000", normalizeHost("example.com"))
        assertEquals("192.168.1.4:8000", normalizeHost("192.168.1.4"))
    }

    @Test
    fun `normalizeHost strips schemes and paths`() {
        assertEquals("example.com:8000", normalizeHost("http://example.com/"))
        assertEquals("example.com:8000", normalizeHost("https://example.com/join"))
        assertEquals("10.0.0.5:9000", normalizeHost("ws://10.0.0.5:9000"))
        assertEquals("192.168.1.4:8000", normalizeHost(" 192.168.1.4/ "))
    }

    @Test
    fun `normalizeHost rejects a blank host`() {
        assertNull(normalizeHost(""))
        assertNull(normalizeHost("   "))
        assertNull(normalizeHost("http://"))
    }

    private fun raceState() = PlayerUiState(
        name = "Kim",
        host = "10.0.0.5:8000",
        autoJoin = false,
        link = Link.LIVE,
        phase = GamePhase.ENDED,
        me = PlayerStatus.ELIMINATED,
        code = "OLD1",
        playerCount = 4,
        maxPlayers = 8,
        countdown = 3,
        powerups = mapOf("boost" to 1),
        winnerName = "Ada",
        nextRaceIn = 7,
        readyCount = 2,
        readySent = true,
        banner = Banner.WaitingForNext,
        problem = Problem(ProblemKind.UNREACHABLE),
    )
}
