# Life Arena

A two-player competitive game built on Conway's Game of Life.

Life Arena turns Conway's cellular automaton into a duel. The board is a 200 x 100 grid split by
a centre line: player 1 owns the left half, player 2 the right. Instead of drawing patterns and
watching them, two players spend an economy on formations — a cannon that fires gliders every
30 generations, a shield that ignores friendly fire, and a bomb that can be dropped on enemy
ground — and the board is then evolved 60 generations at a time. Every cell on the board has an
owner: a surviving cell keeps its owner, and a newborn cell joins the player who owns most of its
three parents. Because a birth always has exactly three parents, a strict majority always exists,
so the ownership rule needs no tie-break. A cell that dies with an enemy cell beside it scores
a point and pays a coin to that enemy. After 15 rounds the higher score wins.

**Author:** Xiao Han (INFOSCI 102 final project)

## Requirements

- Python 3.10 or newer (tested on CPython 3.14.6)
- Tkinter, which ships with the standard CPython installer on Windows and macOS
- No third-party packages. Nothing to install with `pip`. Standard library only.

## Run it

```bash
python life_arena.py          # open the game window (hot seat, two players)
python life_arena.py demo     # watch a scripted match, no input needed
python life_arena.py test     # run the 27 built-in unit tests
```

`python life_arena.py test` prints `Ran 27 tests in ...` followed by `OK`.

## How to play

Both players share one mouse (hot seat). In each round:

1. Player 1 picks a unit from the right-hand panel and clicks the board to place it.
2. Player 1 may place as many units as they can afford, then presses **PASS** to end their turn.
3. Player 2 does the same on the right half, then presses **PASS**.
4. The board evolves 60 generations and the round is scored.
5. After 15 rounds, the higher score wins.

## Inputs and outputs

| Input | Effect |
|---|---|
| Left click | Place the selected unit |
| Right click | Flip the formation upside down |
| PASS button | End your turn |

Coordinates are the top-left corner of the formation. The dashed arrow shows which way the
selected cannon will fire.

**Outputs**

- A live board in the window, with the centre line, both scores and both economies.
- One line of report per round, and the result at the end. The last two lines of a match look
  like this:

```
round 15  +739/+790 pts  deaths 1404/6460  Player 1 790 pts / 137 cells  Player 2 739 pts / 275 cells
MATCH OVER   player 1 wins
```

## Units

| Unit | Cost | Shape | Where it may go |
|---|---|---|---|
| Cannon | 25 | Gosper glider gun, 36 x 9 | your own half only |
| Shield | 15 | block, 2 x 2 | your own half only |
| Bomb | 150 | acorn, 7 x 3 | anywhere, including enemy ground |

## Files

| File | What it is |
|---|---|
| `life_arena.py` | The whole game: about 470 lines of game code plus about 200 lines of unit tests, standard library only |
| `Replication_Instructions.docx` | Step-by-step instructions to rebuild and rerun this project |
| `AI_Use_and_External_Resources_Disclosure.docx` | AI use and external resources disclosure |

## The rule, in one sentence

A live cell with two or three live neighbours survives and keeps its owner; a dead cell with
exactly three live neighbours is born and joins the player who owns most of its three parents.
The world is a cylinder: the top edge joins the bottom edge, but the left and right edges are
walls, so a glider that flies off the side dies there.
