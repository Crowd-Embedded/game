(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.RaceFeed = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  const FRAME_RING_SIZE = 30;
  const DEFAULT_LANES = 6;

  // One Game Event reducer for the spectator display. The feed owns the Game
  // Session view — phase, Game Code, Players, world frames, winner and
  // next-race counts — and knows nothing about the DOM, canvas or timers. The
  // only environment it reads is the clock handed in by the caller.
  function createFeed(options = {}) {
    const clock = typeof options.now === 'function' ? options.now : () => 0;

    let phase = 'disconnected';
    let code = null;
    let playerCount = 0;
    let maxPlayers = 0;
    let players = [];
    let obstacles = [];
    let powerups = [];
    let lanes = DEFAULT_LANES;
    let finishX = null;
    let catchUpDistance = null;
    let winner = null;
    let nextRaceIn = null;
    let readyCount = 0;
    let readyTotal = 0;

    let frames = [];
    let latest = null;

    // The one new-Game-Code reset: no frame, Obstacle, Powerup, winner,
    // next-race count or Track geometry survives into the next Game Session.
    function resetSession() {
      frames = [];
      latest = null;
      players = [];
      obstacles = [];
      powerups = [];
      lanes = DEFAULT_LANES;
      finishX = null;
      catchUpDistance = null;
      winner = null;
      nextRaceIn = null;
      readyCount = 0;
      readyTotal = 0;
    }

    function reset() {
      code = null;
      phase = 'disconnected';
      playerCount = 0;
      maxPlayers = 0;
      resetSession();
    }

    function pushWorld(data) {
      const frame = { t: clock(), data };
      frames.push(frame);
      while (frames.length > FRAME_RING_SIZE) frames.shift();
      latest = data;

      players = data.players;
      if (Array.isArray(data.obstacles)) obstacles = data.obstacles;
      if (Array.isArray(data.powerups)) powerups = data.powerups;
      if (Number.isInteger(data.lanes) && data.lanes > 0) lanes = data.lanes;
      if (typeof data.finish_x === 'number') finishX = data.finish_x;
      if (typeof data.catch_up_distance === 'number') catchUpDistance = data.catch_up_distance;
    }

    function blendWorld(a, b, alpha) {
      const prev = new Map((a.players || []).map((p) => [p.id, p]));
      const blended = (b.players || []).map((pb) => {
        const pa = prev.get(pb.id);
        if (!pa) return pb;
        return {
          ...pb,
          x: pa.x + (pb.x - pa.x) * alpha,
          y: pa.y + (pb.y - pa.y) * alpha,
        };
      });
      return { ...b, players: blended };
    }

    function sample(time) {
      if (!frames.length) return latest;
      if (time <= frames[0].t) return frames[0].data;

      for (let i = frames.length - 1; i >= 0; i -= 1) {
        const a = frames[i];
        if (a.t > time) continue;
        const b = frames[i + 1];
        if (!b) return a.data;
        const span = b.t - a.t;
        const alpha = span > 0 ? Math.min(1, (time - a.t) / span) : 1;
        return blendWorld(a.data, b.data, alpha);
      }
      return frames[0].data;
    }

    function current() {
      return {
        phase,
        code,
        playerCount,
        maxPlayers,
        players,
        obstacles,
        powerups,
        lanes,
        finishX,
        catchUpDistance,
        winner,
        nextRaceIn,
        readyCount,
        readyTotal,
      };
    }

    // Returns `{ type }` for the Game Event it consumed, plus `newSession` on
    // `state` when the Game Code changed. Unknown events keep the view
    // untouched; malformed input reports a null type instead of throwing.
    function apply(message) {
      if (!message || typeof message !== 'object' || typeof message.type !== 'string') {
        return { type: null };
      }

      switch (message.type) {
        case 'state': {
          const newSession = Boolean(message.code) && message.code !== code;
          if (newSession) {
            code = message.code;
            resetSession();
          }
          if (typeof message.state === 'string') phase = message.state;
          if (typeof message.player_count === 'number') playerCount = message.player_count;
          if (typeof message.max_players === 'number') maxPlayers = message.max_players;
          return { type: 'state', newSession };
        }

        case 'countdown_started':
          phase = 'countdown';
          winner = null;
          nextRaceIn = null;
          readyCount = 0;
          readyTotal = 0;
          return { type: 'countdown_started' };

        case 'game_started':
          phase = 'playing';
          winner = null;
          nextRaceIn = null;
          readyCount = 0;
          readyTotal = 0;
          if (Array.isArray(message.obstacles)) obstacles = message.obstacles;
          if (Array.isArray(message.powerups)) powerups = message.powerups;
          return { type: 'game_started' };

        case 'world':
          if (!Array.isArray(message.players)) return { type: 'world' };
          pushWorld(message);
          return { type: 'world' };

        case 'game_ended':
          phase = 'ended';
          winner = message.winner || null;
          nextRaceIn =
            typeof message.next_race_in === 'number' ? message.next_race_in : null;
          readyCount = 0;
          readyTotal = 0;
          return { type: 'game_ended' };

        case 'next_race_ready':
          if (typeof message.ready_count === 'number') readyCount = message.ready_count;
          if (typeof message.player_count === 'number') readyTotal = message.player_count;
          return { type: 'next_race_ready' };

        case 'player_joined':
          if (typeof message.player_count === 'number') playerCount = message.player_count;
          // The backend sends max_players on every state and player_joined. Do
          // not fall back to DEFAULT_LANES: ADR-0001 keeps MAX_PLAYERS and
          // LANES independent even though both happen to be six.
          if (typeof message.max_players === 'number') maxPlayers = message.max_players;
          if (Array.isArray(message.players)) {
            // Show joined Players on the road before the race starts, with no
            // Track geometry invented: the Finish gate and camera wait for the
            // first real world frame.
            const pseudo = { players: message.players };
            players = message.players;
            frames = [{ t: clock(), data: pseudo }];
            latest = pseudo;
          }
          return { type: 'player_joined' };

        default:
          return { type: message.type };
      }
    }

    return { apply, sample, current, reset };
  }

  return { createFeed };
});
