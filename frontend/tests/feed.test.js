const test = require('node:test');
const assert = require('node:assert/strict');

const { createFeed } = require('../feed.js');

function newFeed() {
  let now = 0;
  const feed = createFeed({ now: () => now });
  return { feed, setNow: (value) => { now = value; } };
}

function world(overrides = {}) {
  return {
    type: 'world',
    lanes: 6,
    finish_x: 1000,
    catch_up_distance: 80,
    players: [],
    obstacles: [],
    powerups: [],
    ...overrides,
  };
}

function player(id, x, extra = {}) {
  return { id, x, y: 0, lane: 1, color: '#00ff88', ...extra };
}

test('a new Game Code resets frames, geometry, obstacles, winner and counts', () => {
  const { feed, setNow } = newFeed();
  feed.apply({ type: 'state', code: 'AAAA', state: 'playing', player_count: 3, max_players: 6 });
  feed.apply(world({
    players: [player('a', 40)],
    obstacles: [{ x: 90, lane: 1, span: 1, height: 8 }],
    powerups: [{ x: 120, lane: 2 }],
    lanes: 5,
    finish_x: 900,
    catch_up_distance: 70,
  }));
  feed.apply({ type: 'game_ended', winner: { name: 'Ada', color: '#fff' }, next_race_in: 6 });
  feed.apply({ type: 'next_race_ready', ready_count: 2, player_count: 3 });
  setNow(10);

  const result = feed.apply({ type: 'state', code: 'BBBB', state: 'waiting', player_count: 0, max_players: 6 });
  const state = feed.current();

  assert.deepEqual(result, { type: 'state', newSession: true });
  assert.equal(feed.sample(10), null);
  assert.deepEqual(state.players, []);
  assert.deepEqual(state.obstacles, []);
  assert.deepEqual(state.powerups, []);
  assert.equal(state.winner, null);
  assert.equal(state.nextRaceIn, null);
  assert.equal(state.readyCount, 0);
  assert.equal(state.readyTotal, 0);
  assert.equal(state.finishX, null);
  assert.equal(state.catchUpDistance, null);
  assert.equal(state.lanes, 6);
  assert.equal(state.code, 'BBBB');
  assert.equal(state.phase, 'waiting');
});

test('the same Game Code is not a new session', () => {
  const { feed } = newFeed();
  feed.apply({ type: 'state', code: 'AAAA', state: 'waiting', player_count: 0, max_players: 6 });
  feed.apply(world({ players: [player('a', 5)] }));

  const result = feed.apply({ type: 'state', code: 'AAAA', state: 'playing', player_count: 1, max_players: 6 });

  assert.deepEqual(result, { type: 'state', newSession: false });
  assert.equal(feed.current().players.length, 1);
});

test('world frames interpolate and sample clamps before and after the ring', () => {
  const { feed, setNow } = newFeed();
  setNow(0);
  feed.apply(world({ players: [player('a', 0)] }));
  setNow(100);
  feed.apply(world({ players: [player('a', 100)] }));

  assert.equal(feed.sample(50).players[0].x, 50);
  assert.equal(feed.sample(-5).players[0].x, 0);
  assert.equal(feed.sample(1000).players[0].x, 100);
});

test('the frame ring keeps only the newest thirty world frames', () => {
  const { feed, setNow } = newFeed();
  for (let i = 0; i < 40; i += 1) {
    setNow(i * 10);
    feed.apply(world({ players: [player('a', i * 10)] }));
  }

  // Frames 0..9 have been shifted out; the oldest retained frame is frame 10.
  assert.equal(feed.sample(0).players[0].x, 100);
  assert.equal(feed.sample(390).players[0].x, 390);
});

test('player_joined shows a players-only pseudo-world and clears the ring', () => {
  const { feed, setNow } = newFeed();
  feed.apply({ type: 'state', code: 'AAAA', state: 'waiting', player_count: 0, max_players: 6 });
  setNow(0);
  feed.apply(world({ players: [player('a', 90)], obstacles: [{ x: 200, lane: 1 }] }));
  setNow(500);

  feed.apply({
    type: 'player_joined',
    player_count: 2,
    max_players: 6,
    players: [player('a', 0), player('b', 0)],
  });

  const sampled = feed.sample(500);
  const state = feed.current();
  assert.deepEqual(sampled.players.map((p) => p.id), ['a', 'b']);
  assert.equal(sampled.finish_x, undefined);
  assert.deepEqual(state.players.map((p) => p.id), ['a', 'b']);
  assert.equal(state.playerCount, 2);
  // No frame from the old race can be blended in.
  assert.deepEqual(feed.sample(0).players.map((p) => p.id), ['a', 'b']);
});

test('player_joined without max_players keeps the state count', () => {
  // MAX_PLAYERS and LANES are independent (ADR-0001); the feed must not
  // borrow the Lane count as a player-count fallback.
  const { feed } = newFeed();
  feed.apply({ type: 'state', code: 'AAAA', state: 'waiting', player_count: 0, max_players: 8 });
  feed.apply({ type: 'player_joined', player_count: 1, players: [player('a', 0)] });

  assert.equal(feed.current().maxPlayers, 8);
  assert.equal(feed.current().lanes, 6);
});

test('game_ended and next_race_ready expose winner, ready count and total', () => {
  const { feed } = newFeed();
  feed.apply({ type: 'state', code: 'AAAA', state: 'playing', player_count: 4, max_players: 6 });
  const winner = { name: 'Ada', color: '#ffcc00' };
  feed.apply({ type: 'game_ended', winner, next_race_in: 6 });

  let state = feed.current();
  assert.deepEqual(state.winner, winner);
  assert.equal(state.nextRaceIn, 6);
  assert.equal(state.phase, 'ended');

  feed.apply({ type: 'next_race_ready', ready_count: 3, player_count: 4 });
  state = feed.current();
  assert.equal(state.readyCount, 3);
  assert.equal(state.readyTotal, 4);

  feed.apply({ type: 'next_race_ready', ready_count: 4 });
  assert.equal(feed.current().readyCount, 4);
  assert.equal(feed.current().readyTotal, 4);
});

test('countdown_started clears the previous winner and next-race counts', () => {
  const { feed } = newFeed();
  feed.apply({ type: 'state', code: 'AAAA', state: 'ended', player_count: 2, max_players: 6 });
  feed.apply({ type: 'game_ended', winner: { name: 'Ada' }, next_race_in: 6 });
  feed.apply({ type: 'next_race_ready', ready_count: 2, player_count: 2 });

  feed.apply({ type: 'countdown_started', time_remaining: 5 });

  const state = feed.current();
  assert.equal(state.winner, null);
  assert.equal(state.nextRaceIn, null);
  assert.equal(state.readyCount, 0);
  assert.equal(state.readyTotal, 0);
  assert.equal(state.phase, 'countdown');
});

test('game_started stores the announced obstacles and powerups', () => {
  const { feed } = newFeed();
  feed.apply({ type: 'state', code: 'AAAA', state: 'countdown', player_count: 2, max_players: 6 });
  const obstacles = [{ x: 100, lane: 1, span: 1, height: 8 }];
  const powerups = [{ x: 140, lane: 2 }];

  feed.apply({ type: 'game_started', obstacles, powerups, time_remaining: 90 });

  const state = feed.current();
  assert.equal(state.phase, 'playing');
  assert.deepEqual(state.obstacles, obstacles);
  assert.deepEqual(state.powerups, powerups);
});

test('unknown and malformed messages are ignored', () => {
  const { feed } = newFeed();
  feed.apply({ type: 'state', code: 'AAAA', state: 'waiting', player_count: 1, max_players: 6 });

  assert.deepEqual(feed.apply({ type: 'mystery' }), { type: 'mystery' });
  assert.deepEqual(feed.apply({}), { type: null });
  assert.deepEqual(feed.apply(null), { type: null });
  assert.deepEqual(feed.apply('state'), { type: null });

  const state = feed.current();
  assert.equal(state.phase, 'waiting');
  assert.equal(state.code, 'AAAA');
  assert.equal(state.playerCount, 1);
});

test('Lane and Finish geometry come from every world frame', () => {
  const { feed } = newFeed();
  feed.apply({ type: 'state', code: 'AAAA', state: 'playing', player_count: 2, max_players: 6 });
  feed.apply(world({ lanes: 5, finish_x: 900, catch_up_distance: 70 }));

  let state = feed.current();
  assert.equal(state.lanes, 5);
  assert.equal(state.finishX, 900);
  assert.equal(state.catchUpDistance, 70);

  feed.apply(world({ lanes: 6, finish_x: 1200, catch_up_distance: 95 }));
  state = feed.current();
  assert.equal(state.lanes, 6);
  assert.equal(state.finishX, 1200);
  assert.equal(state.catchUpDistance, 95);
});

test('reset returns the feed to its initial state', () => {
  const { feed } = newFeed();
  feed.apply({ type: 'state', code: 'AAAA', state: 'playing', player_count: 2, max_players: 6 });
  feed.apply(world({ players: [player('a', 10)] }));

  feed.reset();

  const state = feed.current();
  assert.equal(state.phase, 'disconnected');
  assert.equal(state.code, null);
  assert.deepEqual(state.players, []);
  assert.equal(feed.sample(0), null);
});
