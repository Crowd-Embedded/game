# 2D Game

A multiplayer 2D game where players join via code, play in timed sessions, and spectators watch live.

## Language

**Game Session**:
A single round of play: players join during WAITING, countdown starts when 2+ players have joined, PLAYING runs until the winning Player has landed past the Finish Line, until only one Player remains un-eliminated, or until the time limit, then the result is shown before the session ends.
_Avoid_: Game, round, match

**Track**:
The horizontal course Players race along, measured in pixels from the start line to the Finish Line and always six Lanes wide. Racers run forward on their own; their height above the Track is non-zero only while Jumping.
_Avoid_: Course, map, level, field

**Lane**:
One of the six fixed strips the Track is divided into, counted left to right from 1. A Player occupies one Lane at a time and moves between them at will (see Lane Change); a Lane holds at most one Player.
_Avoid_: Row, column, line, file, position

**Lane Change**:
Moving a Player from one Lane into an adjacent one. It is instantaneous, costs no speed, and is allowed mid-Jump.
_Avoid_: Swerve, strafe, slide, switch lanes

**Finish Line**:
The position on the Track where a race ends; the first Player to reach it wins.
_Avoid_: Goal, end, goal line

**Obstacle**:
Something standing on the Track that a Player must Jump over or move around. Every Obstacle has a height, and a Player clears it only by being above that height as they cross it.
_Avoid_: Block, prop, hazard

**Crate**:
A single-Lane Obstacle low enough for a Jump to clear. A grounded Player who crosses one is slowed.
_Avoid_: Box, barrel

**Wall**:
A two-Lane Obstacle exactly twice the height of a Crate, so no Jump clears it. A Player must change Lane to get past one.
_Avoid_: Barrier, fence, big box

**Jump**:
One of a Player's controls: it lifts the Player above the Track for a moment, clearing Crates and never Walls. Jumps do not stack — a press while airborne does nothing.
_Avoid_: Leap, hop, boost

**Pack Collision**:
What happens when two Players end up in the same Lane: both are slowed, then each is randomly assigned one of the two Lanes involved, so a Lane Change can be thrown back. Chains resolve on the following tick.
_Avoid_: Bump, crash, overlap, side-swipe

**Eliminated**:
A Player who has fallen more than the chase-camera distance behind the leader. Eliminated Players freeze in place, vacate their Lane, can no longer win, and are no longer drawn, because the camera has left them behind.
_Avoid_: Out, dead, disqualified, DNF

**Player**:
A connected participant in a Game Session, identified by a client_id and linked to a WebSocket for receiving game events. The Player's name and colour belong to their Player Seat, so they survive a session rotation.
_Avoid_: User, client, member

**Player Seat**:
A Player's remembered identity — client_id, name and colour — owned by the Game Lifecycle instead of a Game Session. During the result window a Player opts in to the next race; an opted-in seat is rebuilt into the new Game Session with the same client_id and colour, and its WebSocket is carried over rather than closed. Names are unique across open seats: a name nobody asked for is generated (and suffixed if the pool repeats), while a requested name another seat holds is refused so the Player can pick again.
_Avoid_: Account, profile, slot, user

**Spectator**:
A read-only observer connected to a Game Session via WebSocket. Spectators see the same events as Players but cannot participate.
_Avoid_: Observer, viewer, watcher

**Game State**:
The current phase of a Game Session: WAITING (open for join), COUNTDOWN (about to start), PLAYING (in progress), ENDED (result shown before the next session).
_Avoid_: Status, phase, stage

**Game Code**:
An 4-letter uppercase string that Players use to join the current Game Session. A new code is generated when each session ends.
_Avoid_: Join code, room code, password, token

**Game Event**:
An outbound message sent to Players and Spectators describing a change in Game State or Game Session membership.
_Avoid_: message, packet, notification

**Game Lifecycle**:
The orchestration of Game Session creation and rotation (generating a new Game Code after each session ends, prompting Players to race again, and carrying opted-in Player Seats into the next session).
_Avoid_: Lobby, matchmaking, coordinator
