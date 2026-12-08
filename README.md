# Barrel Breaker: Frontier Trail

A Western arcade game with 20 stages, Story saves, Arcade, Timed and four difficulty settings. The Flask edition adds accounts and private stage-result history to the game.

## Run locally

Install Python 3.12, open a terminal in this folder, run `python -m pip install -r requirements.txt`, then run `python app.py`. Open http://127.0.0.1:5000 in Chrome or Edge. SQLite creates `data/barrel.sqlite3` on first launch. For an HTTPS deployment set `BARREL_SECURE_COOKIE=1` and point `BARREL_DATABASE` to a persistent writable volume.

## Plan

The audience is players who want short arcade sessions. A lunar runner offers lane switching and jumping, while a Western paddle game has one directional control and makes level layouts easy to compare. We chose the paddle game for its compact rules and for the opportunity to test a difficulty curve.

1. Create an account and sign in before launching.
2. Select a rider and difficulty and play a stage with keyboard or on-screen controls.
3. Save the result when a stage clears or a Story stage ends.
4. Sign out and back in and find the result in private history.
5. Change the display name and password.

Research question. How can the game become more demanding without introducing extra inputs? Atari's home Breakout documentation describes clearing the first wall to reveal a second, a measurable increase in challenge using the same paddle. The Strong museum's artifact record dates the original arcade game to 1976 and describes the paddle and wall interaction. The 1976 trade announcement reports that Atari raised ball speed at specific stages of play. These support testing gradually faster play with a cap. The working assumption is that players will tolerate faster Expert-level play if the lower settings ramp more slowly. Record misses per first-stage clear in a playtest spreadsheet and compare settings. This player measure remains untested.

- Atari, *Breakout* home release instructions, original release listed as 1978. https://atari.com/pages/breakout
- The Strong National Museum of Play, *Arcade game: Breakout*, 1976 artifact. https://artsandculture.google.com/asset/arcade-game-breakout/lAGqT3nqUqeBig
- Cash Box, *Atari Releases ‘Breakout’*, June 19, 1976. https://www.worldradiohistory.com/Archive-All-Music/Cash-Box/70s/1976/06-19.pdf

Use Tab and keyboard to reach controls, and test the on-screen buttons on a phone. Chrome smoke testing and automated API checks are documented below. A physical phone check is pending. For privacy, the browser sends a result to Flask over JSON. SQLite stores its account owner, and the history query filters results using the account identified by the session cookie. Story save slots and casual leaderboards stay on the current browser. The separate career research site is linked here. The reciprocal link, publication and peer feedback require follow-up.

https://moo29-sketch.github.io/ml-engineer-career-research/

## First Working Slice

Create an account, choose Arcade, launch the ball and clear the stage. The app posts a result to the server and displays it in private history. Sign out and back in to see it again. A Story game-over also creates a result, which is a quicker route for reviewing.

The client generates one ID per attempt and keeps it for the result. A plain insert would create another row if the same request were sent twice. A database uniqueness rule makes repeated requests safe across server restarts. The automated save test sends the same request twice and verifies exactly one row after reopening the application.

AI helped implement the account layer and tests. The privacy design uses explicit authenticated ownership, and the checks verify isolation, persistence and rejection of invalid stage results.

## Integrated Build

The stage result is tied to the authenticated account. The Account panel shows results and supports display-name and password changes. Changing the password revokes existing logins and creates a new session for the current browser. Session tokens are hashed in SQLite and expire after one hour.

Run `python -m unittest -v`. Four automated tests cover a wrong password, second-account isolation, an expired session, a repeated save, persisted history after sign-out and restart, invalid stage input, display-name changes and password changes. The browser calculates scores, which are intended for personal history. The public competitive leaderboard and validation of game scores on the server are outside this build.

## Improve and Hand Off

Reviewer task. Create a test account with a unique username. Choose Story on Impossible, start and launch stage one, and let the ball drop to finish the attempt quickly. Check that the result appears under Private run history. Sign out, sign back in, and find the same row. Change the display name and password. Sign in as a second test account and check that the first run is absent. Leave a GitHub issue with the first confusing step and what you expected. Once a fix is linked, repeat that step and report the result in the issue.

The real classmate observation, issue, fix and retry are pending. The CI workflow runs the Python checks and JavaScript syntax check on pushes and pull requests once hosted on GitHub. The checks have been run locally. Hosted CI has not yet run.
