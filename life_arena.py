"""Life Arena - a two-player duel on Conway's Game of Life.

    python life_arena.py          open the game window
    python life_arena.py demo     watch a scripted match
    python life_arena.py test     run the built-in tests

Standard library only.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass

WIDTH, HEIGHT = 200, 100                                                                                         
EMPTY, PLAYERS = 0, (1, 2)                                                                                       
CROSSED, SHIELD = 1, 2                                                                                           


# --------------------------------------------------------------------- board
class Grid:                                                                                                      # The board: the only place that stores state
    """Owners plus two flag bits per cell. Rows wrap, columns are walls."""

    def __init__(self, width: int = WIDTH, height: int = HEIGHT) -> None:                                        # Build an empty board
        self.width, self.height = width, height                                                                  
        self.owner = [[EMPTY] * width for _ in range(height)]                                                    
        self.marks = [[0] * width for _ in range(height)]                                                        

    def in_bounds(self, x: int, y: int) -> bool:                                                                 # Is this coordinate inside the board?
        return 0 <= x < self.width and 0 <= y < self.height                                                      

    def get(self, x: int, y: int) -> int:                                                                        # Read one cell
        return self.owner[y][x]                                                                                  # Row first, then column

    def set(self, x: int, y: int, owner: int) -> None:                                                           # Write one cell
        self.owner[y][x] = owner                                                                                 # No validation here: callers check first

    def count(self, owner: int) -> int:                                                                          # How many cells a player owns
        return sum(row.count(owner) for row in self.owner)                                                       # Count per row, then add the rows up

    def to_strings(self) -> list[str]:                                                                           # The board as text, for frames and for tests
        return ["".join(".12"[v] for v in row) for row in self.owner]                                            


def home_side(x: int, owner: int, midline: int) -> bool:                                                         
    return x < midline if owner == 1 else x >= midline                                                           # '<' for player one, '>=' for player two: no gap, no overlap


# ---------------------------------------------------------------------- rule
def step(grid: Grid):                                                                                            # Board in: next board, deaths and crossings out
    """One generation: B3/S23 plus ownership. Returns (board, deaths, crossings).

    Rows are padded with one empty column on each side so the inner loop can
    read x-1 and x+1 without a bounds test.
    """
    width, height = grid.width, grid.height                                                                      
    midline = width // 2                                                                                         
    new = Grid(width, height)                                                                                    
    pad = [[EMPTY] + row + [EMPTY] for row in grid.owner]                                                        # add one cell on both sides, so x-1 and x+1 need no bounds test
    padm = [[0] + row + [0] for row in grid.marks]                                                               
    deaths, crossings = [], []                                                                                   

    for y in range(height):                                                                                      
        up, mid, down = pad[(y + 1) % height], pad[y], pad[(y - 1) % height]                                    
        mu, mm, md = padm[(y + 1) % height], padm[y], padm[(y - 1) % height]                                     # %this symbol connect the top and the botten
        for x in range(width):                                                                                   
            a, b, c, d, f = up[x], up[x + 1], up[x + 2], mid[x], mid[x + 2]
            g, h, k = down[x], down[x + 1], down[x + 2]                                                          
            one = (a == 1) + (b == 1) + (c == 1) + (d == 1) + (f == 1) + (g == 1) + (h == 1) + (k == 1)          # Player-one neighbours; True adds as 1
            two = (a == 2) + (b == 2) + (c == 2) + (d == 2) + (f == 2) + (g == 2) + (h == 2) + (k == 2)          # Player-two neighbours; one+two is the live total
            me, mark = mid[x + 1], mm[x + 1]                                                                     # This cell and its flags; x+1 because of the padding

            if me:                                                                                               
                safe = mark & SHIELD and not (two if me == 1 else one)                                           # A shield dies only to an enemy
                if safe or one + two in (2, 3):                                                                  # Survive on two or three neighbours (S23)
                    new.owner[y][x], new.marks[y][x] = me, mark                                                  # Keep the cell and its flags
                else:                                                                                            # Otherwise it dies
                    deaths.append((x, y, me, (two > 0) if me == 1 else (one > 0)))                               # Record where, whose, and whether an enemy was near
                continue                                                                                         # Done with this cell

            if one + two != 3:                                                                                   
                continue                                                                                         
            who = 1 if one > two else 2                                                                          
            if home_side(x, who, midline):                                                                       # Can not come back
                if sum(1 for flag, value in ((mu[x], a), (mu[x + 1], b), (mu[x + 2], c),
                                             (mm[x], d), (mm[x + 2], f), (md[x], g),
                                             (md[x + 1], h), (md[x + 2], k))
                       if value == who and flag & CROSSED) >= 3:                                                 # Refuse when all three parents are crossed
                    continue                                                                                     # Refused: stays empty
                new.owner[y][x] = who                                                                            # A legal birth at home, no flag
            else:                                                                                                # Otherwise the birth is on the far side
                new.owner[y][x], new.marks[y][x] = who, CROSSED                                                  # Mark it crossed: a one-way ticket
                crossings.append((x, y, who))                                                                    # Record the crossing for the report

    return new, deaths, crossings                                                                                # Next board, plus the two ledgers


# --------------------------------------------------------------------- units
def parse_rle(text: str) -> set[tuple[int, int]]:                                                                # RLE text in, a set of (dx, dy) offsets out
    """Turn RLE lines ("24bo$22bobo!") into a set of (dx, dy) cells."""
    body = "".join(line.strip() for line in text.splitlines()
                   if line.strip() and not line.startswith("#") and "=" not in line)                             # Join lines, drop blanks, '#' comments and the '=' header
    cells, x, y = set(), 0, 0                                                                                    # The result set and the cursor
    for count, symbol in re.findall(r"(\d*)([bo$!])", body):                                                     # Pairs of (digits, symbol)
        n = int(count or 1)                                                                                      # No number means one
        if symbol == "o":                                                                                        # o: live cells
            cells.update((x + i, y) for i in range(n))                                                           # Emit n cells along this row
            x += n                                                                                               # Advance the cursor
        elif symbol == "b":                                                                                      # b: blanks
            x += n                                                                                               # Skip them
        elif symbol == "$":  #use these symbol to represent every small grids
            y += n                                                                                               # Move down n rows
            x = 0                                                                                                # Back to column zero
        else:                                                                                                    # Only '!' is left: end of pattern
            break                                                                                                # Stop reading
    return cells                                                                                                 # Offsets relative to the shape's top-left corner


@dataclass(frozen=True)                                                                                          # Frozen: generated init/repr/eq, and no editing after birth
class Unit:                                                                                                      # A formation: a name, a price, a zone, some cells
    name: str
    cost: int
    zone: str
    cells: frozenset                                                                                             # Four fields; frozenset so the freeze is real

    @property                                                                                                    # Read as an attribute, not a call
    def width(self) -> int:
        return max(cx for cx, _ in self.cells) + 1                                                               # Width derived from the cells, so it cannot go stale

    @property
    def height(self) -> int:                                                                                     # Height likewise
        return max(cy for _, cy in self.cells) + 1                                                               # Tallest y offset plus one

    def placed(self, x: int, y: int, mirror: bool = False, flip: bool = False):  #Flip the image horizontally
        """Board cells for a placement at the top-left corner (x, y)."""
        w, h = self.width, self.height                                                                           # Needed for the mirror arithmetic
        return {(x + (w - 1 - dx if mirror else dx),
                 y + (h - 1 - dy if flip else dy)) for dx, dy in self.cells}                                     # Mirror is w-1-dx, flip is h-1-dy


CANNON = """24bo$22bobo$12b2o6b2o12b2o$11bo3bo4b2o12b2o$2o8bo5bo3b2o$2o8bo3bob2o4bobo
$10bo5bo7bo$11bo3bo$12b2o!"""                                                                                    # Gosper glider gun, 36 cells; the line break is harmless
BLOCK = """2o$2o!"""                                                                                             # A 2x2 block: the shield
ACORN = """bo5b$3bo3b$2o2b3o!"""                                                                                 # A 7-cell acorn: the bomb


def default_units() -> dict[str, Unit]:                                                                          # The price list, kept in one place
    return {"cannon": Unit("cannon", 25, "home", frozenset(parse_rle(CANNON))),
            "shield": Unit("shield", 15, "home", frozenset(parse_rle(BLOCK))),
            "bomb": Unit("bomb", 150, "any", frozenset(parse_rle(ACORN)))}                                       # Name, price, zone, cells; 'any' is why the bomb costs 150


class IllegalMove(Exception):
    """Raised when a submission breaks a rule of the match."""


@dataclass(frozen=True)                                                                                          # Frozen: an order cannot be edited once submitted
class Placement:                                                                                                 # One purchase, remembered until resolve
    owner: int
    unit: Unit
    x: int
    y: int
    flip: bool = False                                                                                           # Who, what, where, and is it flipped

    def cells(self) -> set[tuple[int, int]]:
        return self.unit.placed(self.x, self.y, self.owner == 2, self.flip)                                      # The order's board cells; owner==2 mirrors it


@dataclass                                                                                                       # Deliberately not frozen: money and score change every round
class Player:
    seat: int
    economy: int = 50
    kills: int = 0                                                                                               # The mutable half of the state

    @property
    def name(self) -> str:                                                                                       # A name derived from the seat
        return "Player %d" % self.seat                                                                           # Built from the seat, so the two cannot disagree


# --------------------------------------------------------------------- match
class Match:
    """The state machine: rounds, purchases, passing, resolution, scoring."""

    def __init__(self, width: int = WIDTH, height: int = HEIGHT, rounds: int = 15,
                 generations: int = 60, economy: int = 50, stipend: int = 10) -> None:                           
        self.grid = Grid(width, height)                                                                          
        self.units = default_units()                                                                             
        self.rounds, self.generations, self.stipend = rounds, generations, stipend                               
        self.players = {seat: Player(seat, economy) for seat in PLAYERS}                                         
        self.round = 1                                                                                           
        self.history: list[dict] = []                                                                            
        self.pending: dict[int, list[Placement]] = {1: [], 2: []}                                                
        self.passed: set[int] = set()                                                                            

    @property
    def finished(self) -> bool:                                                                                  # Is the match over?
        return self.round > self.rounds                                                                          # Past the last round means finished

    @property
    def ready(self) -> bool:                                                                                     # Have both seats passed?
        return len(self.passed) == 2                                                                             # Both seats in the set means the turn is done

    def begin_round(self) -> None:                                                                               # Open a round: clear the turn state and pay the stipend
        if self.finished:
            raise IllegalMove("the match is over")                                                               # Guard: a finished match cannot start again
        self.pending, self.passed = {1: [], 2: []}, set()                                                        # Fresh purchases and fresh passes, in one line
        for player in self.players.values():
            player.economy += self.stipend                                                                       # The guaranteed income: nobody can be locked out

    def check(self, owner: int, unit: Unit, x: int, y: int, flip: bool = False):
        """The cells this placement would take, or IllegalMove."""
        cells = unit.placed(x, y, owner == 2, flip)                                                              
        taken = {c for p in self.pending[1] + self.pending[2] for c in p.cells()}                                # Cells already occupied by the same player in this turn
        for cx, cy in cells:                                                                                     
            if not self.grid.in_bounds(cx, cy):
                raise IllegalMove("%s would fall off the board" % unit.name)                                     # Rule one: inside the board
            if unit.zone == "home" and not home_side(cx, owner, self.grid.width // 2):
                raise IllegalMove("%s may not cross the line" % unit.name)                                       # Rule two: a 'home' unit may not cross the line
            if self.grid.get(cx, cy) != EMPTY or (cx, cy) in taken:
                raise IllegalMove("%s would land on a cell claimed this turn" % unit.name)                       # Rule three: empty, and not be occupied this turn
        return cells                                                                                             

    def submit(self, owner: int, unit: Unit, x: int, y: int, flip: bool = False) -> Placement:                   # The only way to spend money and record a purchase
        if owner in self.passed:
            raise IllegalMove("%s already ended this turn" % self.players[owner].name)                           # if pass can not do anything
        player = self.players[owner]                                                                             
        if player.economy < unit.cost:
            raise IllegalMove("%s cannot afford %s" % (player.name, unit.name))                                  # Affordability first: the more useful message
        self.check(owner, unit, x, y, flip)                                                                      # Shared geometry and placement rules
        player.economy -= unit.cost                                                                              # Charged only after everything passed
        placement = Placement(owner, unit, x, y, flip)
        self.pending[owner].append(placement)                                                                    # Recorded; the board is not touched until resolve
        return placement                                                                                         # Return the order, so a caller or a test can inspect it

    def pass_turn(self, owner: int) -> None:
        self.passed.add(owner)                                                                                   # Ending a turn {} --> {1} -->{1, 2}

    def territory(self) -> dict[int, int]:
        return {seat: self.grid.count(seat) for seat in PLAYERS}                                                 # Cells per seat

    def scores(self) -> dict[int, int]:
        return {seat: self.players[seat].kills for seat in PLAYERS}                                              # The score: kills over the whole match

    def resolve(self) -> dict:                                                                                   # Apply purchases, run the generations, score, close
        midline = self.grid.width // 2                                                                           # Centre line, for marking far-side placements
        for owner in PLAYERS:
            for placement in self.pending[owner]:                                                                
                for cx, cy in placement.cells():
                    self.grid.set(cx, cy, owner)                                                                 # Write the unit onto the board
                    flag = SHIELD if placement.unit.name == "shield" else 0                                      # Flag the shield, so the rule engine ignores friendly fire
                    self.grid.marks[cy][cx] = flag | (0 if home_side(cx, owner, midline) else CROSSED)           # Combine the shield bit with the crossed bit

        frames, deaths, crossings = [], {1: 0, 2: 0}, {1: 0, 2: 0}                                               
        for _ in range(self.generations):                                                                        # Sixty generations per round
            self.grid, wiped, crossed = step(self.grid)                                                          # One generation, plus its two ledgers
            for _, _, owner, enemy_near in wiped:                                                                # Every death, scoring or not
                deaths[owner] += 1                                                                               
                if enemy_near:                                                                                   
                    winner = 3 - owner                                                                           
                    self.players[winner].kills += 1
                    self.players[winner].economy += 1                                                            # A kill is a point and a coin
            for _, _, owner in crossed:
                crossings[owner] += 1                                                                            
            frames.append(self.grid.to_strings())                                                                #keep the frame

        report = {"round": self.round, "deaths": deaths, "crossings": crossings,
                  "kills": {s: self.players[3 - s].kills for s in PLAYERS},
                  "population": self.territory(),
                  "economy": {s: self.players[s].economy for s in PLAYERS},
                  "frames": frames}                                                                              
        self.history.append(report)                                                                             
        self.pending, self.passed = {1: [], 2: []}, set()                                                        
        self.round += 1                                                                                          
        return report                                                                                            

    def winner(self) -> int:                                                                                     
        scores, cells = self.scores(), self.territory()                                                          # Scores first, territory second
        for table in (scores, cells):
            if table[1] != table[2]:                                                                             
                return 1 if table[1] > table[2] else 2                                                           # Higher wins
        return 0                                                                                                 # Neither table differed: a draw


# ------------------------------------------------------------------ reporting
def report_line(match: Match, report: dict) -> str:                                                              # Take the match and one round's report
    scores, cells = match.scores(), match.territory()                                                            # Ask the match for its running totals
    return ("round %d  +%d/+%d pts  deaths %d/%d  %s"
            % (report["round"], report["kills"][1], report["kills"][2],
               report["deaths"][1], report["deaths"][2],
               "  ".join("%s %d pts / %d cells" % (match.players[s].name, scores[s], cells[s])                   # Round, points this round, deaths, then both standings
                         for s in PLAYERS)))                                                                     # Built by joining over PLAYERS, so a third seat needs no change


# --------------------------------------------------------------------- window
CELL = 5                                                                                                         # Pixels per cell: 200x100 becomes 1000x500
COLOUR = ("#39d353", "#ff4d6d")                                                                                  # Player colours, indexed by owner-1


class GameWindow:
    """A plain tkinter front end: the board, four buttons, a status line."""

    def __init__(self, match: Match) -> None:                                                                    
        import tkinter as tk                                                                                     
        self.tk, self.match = tk, match                                                                          
        self.root = tk.Tk()                                                                                      
        self.root.title("Life Arena")                                                                            
        self.seat, self.unit, self.flip, self._last = 1, "cannon", False, None                                   
        grid = match.grid                                                                                        
        self.canvas = tk.Canvas(self.root, width=grid.width * CELL, height=grid.height * CELL,
                                bg="#101018", highlightthickness=0)                                              
        self.canvas.grid(row=0, column=0, rowspan=2, padx=8, pady=8)                                            
        self.canvas.bind("<Button-1>", self._click)                                                            
        self.canvas.bind("<Button-3>", self._flip)                                                              
        self.canvas.bind("<Motion>", self._ghost)                                                                # mouse --->361
        self.canvas.create_line(grid.width // 2 * CELL, 0, grid.width // 2 * CELL,
                                grid.height * CELL, fill="#ffd166", width=2)                                    
        self.panel = tk.Frame(self.root)
        self.panel.grid(row=0, column=1, sticky="n")                                                             
        for name, unit in sorted(match.units.items()):                                                           
            tk.Button(self.panel, text="%s %d" % (name, unit.cost), width=12,
                      command=lambda n=name: setattr(self, "unit", n)).pack(pady=2)                             
        tk.Button(self.panel, text="PASS", width=12, command=self._pass).pack(pady=12)                           
        self.status = tk.Label(self.root, text="", justify="left", anchor="w", width=34)                         
        self.status.grid(row=1, column=1, sticky="nw")                                                         
        self.start()                                                                                             # Start round one

    def paint(self, rows=None) -> None:                                                                          # update the new grib
        """Draws only living cells, so a frame costs about a millisecond."""
        self.canvas.delete("cell", "ghost")                                                                      # One call clears last frame's cells and the ghost
        grid = self.match.grid                                                                                   
        for y in range(grid.height):
            row = rows[y] if rows else None                                                                      # Walk rows; a frame is text, the live board is not
            for x in range(grid.width):                                                                          # Walk columns
                owner = grid.get(x, y) if row is None else (0 if row[x] == "." else int(row[x]))                 # Read the owner from the frame or from the grid
                if owner:                                                                                        # Only living cells: the board stays sparse
                    self.canvas.create_rectangle(
                        x * CELL, y * CELL, x * CELL + CELL - 1, y * CELL + CELL - 1,
                        fill=COLOUR[owner - 1], width=0, tags="cell")                                            # One rectangle per living cell, tagged for deletion

    def say(self) -> None:                                                                                       # Refresh the whole status panel
        match = self.match
        scores, cells = match.scores(), match.territory()                                                        # Local references, so the lookups happen once
        self.status.configure(text="round %d / %d\n\nP1 %d pts  %d cells  %d eco\n"                              # update the status
                                   "P2 %d pts  %d cells  %d eco\n\n%s"  
                              % (match.round, match.rounds, scores[1], cells[1],
                                 match.players[1].economy, scores[2], cells[2],
                                 match.players[2].economy,
                                 ("Player %d to place" % self.seat + (", flipped" if self.flip else ""))
                                 if self.seat else "evolving"))                                                  # Round, scores, cells, economies, and whose turn

    def start(self) -> None:                                                                                     
        self.match.begin_round()                                                                                 
        self.seat, self.flip, self._last = 1, False, None                                                        
        self.paint()
        self.say()                                                                                               

    def _ghost(self, event) -> None:                                                                             
        """A rough box where the unit would land, plus which way a cannon fires."""
        self._last = event                                                                                       # Remembered, so a right click redraws without moving
        self.canvas.delete("ghost")                                                                              # Delete the previous preview
        if not self.seat:
            return                                                                                               
        unit = self.match.units[self.unit]                                                                      
        x, y = event.x // CELL, event.y // CELL                                                                  
        try:
            cells = self.match.check(self.seat, unit, x, y, self.flip)                                           #  call check to realize flip
            colour = COLOUR[self.seat - 1]                                                                       # Ask the match, so the preview cannot disagree
        except IllegalMove:
            cells, colour = unit.placed(x, y, self.seat == 2, self.flip), "#8a90a6"                              
        xs = [p[0] for p in cells]
        ys = [p[1] for p in cells]                                                                               # The bounding box: deliberately rough, one rectangle
        self.canvas.create_rectangle(min(xs) * CELL, min(ys) * CELL,
                                     (max(xs) + 1) * CELL, (max(ys) + 1) * CELL,
                                     outline=colour, width=2, dash=(3, 2), tags="ghost")                         # The dashed box, tagged so the next move deletes it
        if unit.name == "cannon":                                                                                
            vx, vy = (-1 if self.seat == 2 else 1), (-1 if self.flip else 1)                                     # Right for player one, left for player two; flip reverses y
            cx = (min(xs) + max(xs) + 1) * CELL / 2
            cy = (min(ys) + max(ys) + 1) * CELL / 2                                                              # Centre of the box, in pixels
            self.canvas.create_line(cx, cy, cx + vx * 12 * CELL, cy + vy * 12 * CELL,
                                    fill=colour, width=2, dash=(4, 3), arrow="last", tags="ghost")               # The arrow: twelve cells long, head at the far end

    def _flip(self, event=None) -> None:
        """Right button turns the formation upside down."""
        self.flip = not self.flip                                                                                # Toggle
        self.say()                                                                                               # The status line shows ', flipped'
        if self._last is not None:
            self._ghost(self._last)                                                                              # Redraw the preview at the same position

    def _click(self, event) -> None:                                                                             # Left click: place the unit
        if not self.seat:
            return                                                                                               # Ignore clicks when it is not a player's turn
        try:
            self.match.submit(self.seat, self.match.units[self.unit],
                              event.x // CELL, event.y // CELL, self.flip)                                       # The one call that changes the game
        except IllegalMove as err:
            self.status.configure(text=str(err))
            return                                                                                               # Show the rule's message instead of crashing
        self.paint()
        self.say()                                                                                               # Redraw at once, then refresh the numbers

    def _pass(self) -> None:                                                                                     # PASS: end this seat's turn
        self.match.pass_turn(self.seat)                                                                          # Recorded in the match
        if self.match.ready:                                                                                     # Both passed: the round resolves
            self.seat = 0                                                                                        # cells are evloving
            report = self.match.resolve()
            self._animate(report["frames"], 0, report)                                                           # Run the round, then play back its frames & Not computed in real time
        else:                                                                                                    # Otherwise the other seat takes over
            self.seat = 3 - self.seat                                                                            # 3 - seat switches 1 to 2 and 2 to 1
            self.flip = False                                                                                    # Reset the flip, so player two starts upright
            self.say()                                                                                           # Name the new player

    def _animate(self, frames, index, report) -> None:                                                           # One frame per call, and schedule the next
        if index < len(frames):
            self.paint(frames[index])                                                                            # More frames: draw this one
            self.root.after(20, lambda: self._animate(frames, index + 1, report))                                # after(20): call again in 20 ms; the lambda captures index
            return                                                                                               # Return: the rest is end-of-round handling
        self.paint()
        self.say()                                                                                               # All frames played: draw the living board
        if self.match.finished:                                                                                  # Last round? Then the match is over
            winner = self.match.winner()                                                                         # Score first, territory as the tie-break, 0 for a draw
            self.panel.destroy()                                                                                 # the match is over: no more buttons to press
            scores = self.match.scores()                                                                         # The final scores
            self.status.configure(text="Match over\n\n%s\n\n%d : %d"
                                  % ("Draw" if winner == 0 else "Player %d wins" % winner,
                                     scores[1], scores[2]))                                                      # Show the result; 'Draw' when the winner is 0
        else:
            self.root.after(300, self.start)                                                                     # Wait 300 ms, then the next round


# ----------------------------------------------------------------------- cli
DEMO = [(1, "cannon", 64, 20), (2, "shield", 101, 24),
        (1, "shield", 96, 24), (2, "cannon", 100, 60),
        (1, None, 0, 0), (2, "shield", 101, 40),
        (1, "shield", 96, 41), (2, None, 0, 0),
        (1, "shield", 96, 80), (2, "shield", 101, 80)]                                                           # The script: seat, unit, x, y; a None unit passes


def run_demo(match: Match) -> None:                                                                              # Run a whole match with no input
    while not match.finished:                                                                                    # Loop until the match reports itself finished
        match.begin_round()                                                                                      # Open the round and pay both stipends
        for index in range(match.round * 2 - 2, match.round * 2):                                                # Round 1 uses indices 0 and 1
            owner, name, x, y = DEMO[index] if index < len(DEMO) else (1, None, 0, 0)                            # Fall back to 'pass' once the script runs out
            if name:                                                                                             # A None name means that seat buys nothing
                try:
                    match.submit(owner, match.units[name], x, y)                                                 # Place it through the ordinary path
                except IllegalMove:
                    pass                                                                                         # Skip an illegal scripted move instead of stopping
        for owner in PLAYERS:
            match.pass_turn(owner)                                                                               # Both seats pass, so the round can resolve
        print(report_line(match, match.resolve()))                                                               # Resolve and print the one-line report
    winner = match.winner()
    print("MATCH OVER   " + ("draw" if winner == 0 else "player %d wins" % winner))                              # After the last round, announce the result


def main(argv=None) -> int:                                                                                      # Entry point; argv is a parameter so tests can call it
    argv = list(sys.argv[1:] if argv is None else argv)                                                          # Read the real command line
    if not argv:
        GameWindow(Match()).root.mainloop()
        return 0                                                                                                 # No arguments: open the window, the only path needing tkinter
    if argv[0] == "demo":
        run_demo(Match())
        return 0                                                                                                 # 'demo' runs the scripted match
    if argv[0] == "test":
        return 0 if _run_tests() else 1                                                                          # 'test' turns the suite's boolean into an exit code
    print("usage: life_arena.py [demo | test]")
    return 2                                                                                                     # Anything else: usage, and exit code 2


# --------------------------------------------------------------------- tests
def _run_tests() -> bool:
    import unittest

    def build(rows):
        grid = Grid(len(rows[0]), len(rows))
        for y, row in enumerate(rows):
            for x, char in enumerate(row):
                if char in "12":
                    grid.set(x, y, int(char))
        return grid

    class Board(unittest.TestCase):
        def test_default_board_is_200_by_100(self):
            grid = Grid()
            self.assertEqual((grid.width, grid.height), (200, 100))

        def test_set_and_get(self):
            grid = Grid(5, 4)
            grid.set(2, 3, 1)
            self.assertEqual((grid.get(2, 3), grid.count(1)), (1, 1))

        def test_text_round_trip(self):
            grid = Grid(6, 4)
            grid.set(1, 1, 1)
            grid.set(4, 2, 2)
            self.assertEqual(build(grid.to_strings()).to_strings(), grid.to_strings())

    class Rule(unittest.TestCase):
        def test_block_is_still(self):
            grid = build(["......", "..11..", "..11..", "......"])
            after, deaths, _ = step(grid)
            self.assertEqual(after.to_strings(), grid.to_strings())
            self.assertEqual(deaths, [])

        def test_blinker_period_two(self):
            grid = build([".......", ".......", ".......", "..111..",
                          ".......", ".......", "......."])
            once, _, _ = step(grid)
            twice, _, _ = step(once)
            self.assertEqual(twice.to_strings(), grid.to_strings())

        def test_birth_majority(self):
            grid = build([".......", ".......", ".1.1...", "..1....",
                          ".......", ".......", "......."])
            after, _, _ = step(grid)
            self.assertEqual(after.get(2, 2), 1)

        def test_glider_moves(self):
            grid = build(["........", "..1.....", "...1....", ".111....",
                          "........", "........", "........", "........"])
            for _ in range(4):
                grid, _, _ = step(grid)
            self.assertEqual(grid.to_strings(), ["........", "........", "...1....",
                                                 "....1...", "..111...", "........",
                                                 "........", "........"])

        def test_glider_settles_at_the_side_wall(self):
            """Columns do not wrap, so a glider runs out of room and turns into a block."""
            grid = build(["........", "..1.....", "...1....", ".111....",
                          "........", "........", "........", "........"])
            for _ in range(40):
                grid, _, _ = step(grid)
            settled = grid.to_strings()
            again, _, _ = step(grid)
            self.assertEqual((again.to_strings(), grid.count(1)), (settled, 4))

        def test_death_next_to_an_enemy_pays(self):
            grid = build(["12....", "......", "......", "......", "......", "......"])
            _, deaths, _ = step(grid)
            self.assertTrue(deaths and all(near for _, _, _, near in deaths))

        def test_lonely_death_pays_nobody(self):
            grid = build(["1.....", "......", "......", "......", "......", "......"])
            _, deaths, _ = step(grid)
            self.assertEqual(deaths, [(0, 0, 1, False)])

    class Units(unittest.TestCase):
        def test_rle_parser(self):
            self.assertEqual(parse_rle("x = 3, y = 2, rule = B3/S23\nbo$2bo!"),
                             {(1, 0), (2, 1)})

        def test_costs_and_zones(self):
            units = default_units()
            self.assertEqual({k: v.cost for k, v in units.items()},
                             {"cannon": 25, "shield": 15, "bomb": 150})
            self.assertEqual((units["bomb"].zone, units["shield"].zone), ("any", "home"))

        def test_the_cannon_is_a_real_gun(self):
            """A Gosper gun is 36 cells and sheds a glider heading south-east."""
            gun = default_units()["cannon"]
            self.assertEqual((len(gun.cells), gun.width, gun.height), (36, 36, 9))
            grid = Grid()
            for x, y in gun.placed(60, 10):
                grid.set(x, y, 1)
            right, down = 95, 19
            for _ in range(120):
                grid, _, _ = step(grid)
            self.assertGreater(max(x for x in range(200) for y in range(100)
                                   if grid.get(x, y)), right + 5)
            self.assertGreater(max(y for x in range(200) for y in range(100)
                                   if grid.get(x, y)), down + 5)

        def test_player_two_is_mirrored(self):
            unit = default_units()["bomb"]
            self.assertNotEqual(unit.placed(40, 10), unit.placed(40, 10, True))

        def test_flip_turns_it_upside_down(self):
            unit = default_units()["bomb"]
            upright = unit.placed(0, 0)
            self.assertEqual({(x, unit.height - 1 - y) for x, y in upright},
                             unit.placed(0, 0, False, True))

        def test_flip_reaches_the_placement(self):
            match = Match(rounds=2)
            match.begin_round()
            match.players[1].economy = 500
            plain = match.units["bomb"].placed(10, 10)
            turned = match.submit(1, match.units["bomb"], 10, 10, flip=True)
            self.assertNotEqual(turned.cells(), plain)
            self.assertEqual(len(turned.cells()), len(plain))

    class Match_(unittest.TestCase):
        def setUp(self):
            self.match = Match(rounds=2, generations=2)
            self.match.begin_round()
            self.shield = self.match.units["shield"]

        def test_stipend_and_costs(self):
            self.assertEqual(self.match.players[1].economy, 60)
            self.match.submit(1, self.shield, 5, 5)
            self.assertEqual(self.match.players[1].economy, 45)

        def test_cannot_afford(self):
            with self.assertRaises(IllegalMove):
                self.match.submit(1, self.match.units["cannon"], 5, 5)
                self.match.submit(1, self.match.units["cannon"], 50, 5)
                self.match.submit(1, self.match.units["cannon"], 5, 50)

        def test_out_of_bounds_raises(self):
            with self.assertRaises(IllegalMove):
                self.match.submit(1, self.shield, 199, 99)

        def test_home_unit_cannot_cross(self):
            with self.assertRaises(IllegalMove):
                self.match.submit(1, self.shield, 99, 10)

        def test_bomb_may_cross(self):
            self.match.players[1].economy = 500
            self.match.submit(1, self.match.units["bomb"], 150, 10)
            self.assertTrue(self.match.pending[1])

        def test_turn_holds_several_placements(self):
            self.match.submit(1, self.shield, 5, 5)
            self.match.submit(1, self.shield, 20, 5)
            self.assertEqual(len(self.match.pending[1]), 2)

        def test_two_players_cannot_claim_the_same_cell(self):
            """Whoever commits first keeps the cell; the other seat is refused.

            Without this, the resolve loop's fixed order would let player two
            overwrite player one's bomb, which quietly favoured player two.
            """
            self.match.players[1].economy = self.match.players[2].economy = 500
            self.match.submit(1, self.match.units["bomb"], 150, 10)
            with self.assertRaises(IllegalMove):
                self.match.submit(2, self.match.units["shield"], 150, 12)

        def test_no_placing_after_passing(self):
            self.match.pass_turn(1)
            with self.assertRaises(IllegalMove):
                self.match.submit(1, self.shield, 5, 5)

        def test_round_resolves_when_both_pass(self):
            self.match.pass_turn(1)
            self.assertFalse(self.match.ready)
            self.match.pass_turn(2)
            self.assertTrue(self.match.ready)
            report = self.match.resolve()
            self.assertEqual((len(report["frames"]), self.match.round), (2, 2))

        def test_winner_is_the_higher_score(self):
            self.match.players[2].kills = 5
            self.match.round = 3
            self.assertTrue(self.match.finished)
            self.assertEqual(self.match.winner(), 2)

        def test_winner_by_territory_on_a_tie(self):
            self.match.grid.set(2, 2, 1)
            self.match.grid.set(3, 2, 1)
            self.match.grid.set(60, 2, 2)
            self.match.round = 3
            self.assertEqual(self.match.winner(), 1)

    loader = unittest.TestLoader()
    suite = unittest.TestSuite(loader.loadTestsFromTestCase(cls)
                               for cls in (Board, Rule, Units, Match_))
    return unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.exit(main())
