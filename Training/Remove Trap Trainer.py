## Remove Traps Turbo Trainer
## This scripts resolves the Remove Traps mini-game automatically.
##
## Copyright Caporale Simone - 2024
##
## This version of the script is inspired from the UOAlive Discord Thread of Thomasthorun (Thanks).
## I copied some ideas like the clicloc search for the gump and the gump size calculation.
## I call it "Turbo Trainer" because it tries to match the actual path with known solutions to speed up the resolution.
##
## My benchmarks:
##  Trap 3x3:  average 27 seconds on 356 tries
##  Trap 4x4:  average 33 seconds om 100 tries
##  Trap 5x5:  average 35 seconds om 245 tries
## (https://github.com/caporalesimone)

# Script by ThomasThorun(https://github.com/ThomasThorun). The Turbo Solver was SimonSoft (https://github.com/caporalesimone/) idea.

# Translated to TazUO Iron Python/GUI by Daennabis. Most of the code remains the same with minor changes for python.

## Updated with Pause/Resume & Stop controls + Auto-Stop at Cap + API.Gumps.* migration + Index bounds fix. Tukaram Nov 2026

import re
import sys
import time
import API

#######################################################################
#                         USER OPTIONS                                #
#######################################################################

# pause will change the delay timer used to grab the trap gump,
# if you are getting dc'd a lot from the script, make the value higher
# pause is in secs so the default of .1 = a tenth of a second.
pause = 0.25

# Automatically stop the script and close the UI when Remove Trap hits its cap?
AUTO_STOP_AT_CAP = True

#######################################################################
#######################################################################

DEBUG = False
STORE_UNKNOWN_SOLUTIONS_ON_FILE = False

# Global Control Flags
PAUSED = False
STOP_SCRIPT = False
ACTIVE_UI = None


def smart_pause(seconds):
    """Sleeps in 0.1s slices while polling UI button clicks and honoring Pause/Stop."""
    global PAUSED, STOP_SCRIPT
    elapsed = 0.0
    step = 0.1
    while elapsed < seconds:
        if STOP_SCRIPT or API.StopRequested:
            return False
        API.ProcessCallbacks()
        while PAUSED and not STOP_SCRIPT and not API.StopRequested:
            API.ProcessCallbacks()
            API.Pause(0.1)
        if STOP_SCRIPT or API.StopRequested:
            return False
        API.Pause(step)
        elapsed += step
    return True


def check_pause_and_stop():
    """Blocks if paused; returns False if stop was requested."""
    global PAUSED, STOP_SCRIPT
    API.ProcessCallbacks()
    while PAUSED and not STOP_SCRIPT and not API.StopRequested:
        API.ProcessCallbacks()
        API.Pause(0.1)
    return not (STOP_SCRIPT or API.StopRequested)


def cleanup_and_exit():
    """Closes the UI gump cleanly and terminates the script."""
    global ACTIVE_UI
    if ACTIVE_UI and ACTIVE_UI.IsValid and ACTIVE_UI.gump1:
        try:
            ACTIVE_UI.gump1.Dispose()
        except Exception:
            pass
    API.Stop()


class Dir:
    Invalid = 0
    Up = 1
    Right = 2
    Down = 3
    Left = 4


class MoveResult:
    Disarmed = 0
    WrongTry = 1
    ValidTry = 2
    SomethingWentWrong = 3


# CIRCUIT UI
class CircuitUI:
    IsValid = False

    def __init__(self, gump_id):
        gump = API.GetGump(gump_id)

        if not gump:
            return

        self.IsValid = True

        w = 629
        h = 435

        self.gump1 = API.Gumps.CreateGump(True, True)
        self.gump1.SetWidth(w)
        self.gump1.SetHeight(h)

        bg = API.Gumps.CreateGumpColorBox(0, "#575757FF")
        bg.SetWidth(w)
        bg.SetHeight(h)
        self.gump1.SetX(100)
        self.gump1.SetY(100)
        self.gump1.Add(bg)

        self.textlist = []
        self.boxlist = []
        for y in range(0, 5):
            for x in range(0, 5):
                box = API.Gumps.CreateGumpColorBox(1, "#FFFFFF")
                box.SetHeight(40)
                box.SetWidth(40)
                box.SetX(105 + x * 40)
                box.SetY(130 + y * 40)
                box.Hue = 1
                self.boxlist.append(box)
                self.gump1.Add(self.boxlist[x + y * 5])
                text = API.Gumps.CreateGumpTTFLabel("?", 24, "#FFFFFF", "alagard")
                text.SetX(119 + x * 40)
                text.SetY(138 + y * 40)
                self.textlist.append(text)
                self.gump1.Add(self.textlist[x + y * 5])

        # info box
        infobox = API.Gumps.CreateGumpColorBox(1, "#000000")
        infobox.SetWidth(250)
        infobox.SetHeight(365)
        infobox.SetX(350)
        infobox.SetY(50)
        self.gump1.Add(infobox)

        titlebox = API.Gumps.CreateGumpColorBox(1, "#292929")
        titlebox.SetWidth(250)
        titlebox.SetHeight(50)
        titlebox.SetX(350)
        titlebox.SetY(20)
        self.gump1.Add(titlebox)

        title1 = API.Gumps.CreateGumpTTFLabel("Remove Trap", 24, "#FFFFFF", "alagard")
        title1.SetX(355)
        title1.SetY(25)
        self.gump1.Add(title1)

        title2 = API.Gumps.CreateGumpTTFLabel("Turbo Trainer", 18, "#FFFFFF", "avadonian")
        title2.SetX(420)
        title2.SetY(50)
        self.gump1.Add(title2)

        self.l_size = API.Gumps.CreateGumpTTFLabel("", 18, "#FFFFFF", "alagard")
        self.l_size.SetX(365)
        self.l_size.SetY(75)
        self.gump1.Add(self.l_size)

        self.l_attempt = API.Gumps.CreateGumpTTFLabel("Attempt #", 18, "#FFFFFF", "alagard")
        self.l_attempt.SetX(365)
        self.l_attempt.SetY(100)
        self.gump1.Add(self.l_attempt)

        self.l_path = API.Gumps.CreateGumpTTFLabel("Path:", 18, "#FFFFFF", "alagard")
        self.l_path.SetX(365)
        self.l_path.SetY(125)
        self.gump1.Add(self.l_path)

        self.l_move = API.Gumps.CreateGumpTTFLabel("Moving:", 18, "#FFFFFF", "alagard")
        self.l_move.SetX(365)
        self.l_move.SetY(150)
        self.gump1.Add(self.l_move)

        self.l_skill = API.Gumps.CreateGumpTTFLabel("", 18, "#FFFFFF", "alagard")
        self.l_skill.SetX(365)
        self.l_skill.SetY(200)
        self.gump1.Add(self.l_skill)

        self.skillbar = API.Gumps.CreateGumpSimpleProgressBar(
            200,
            5,
            "#666666",
            "#0059FF",
            int(API.GetSkill("Remove Trap").Value),
            int(API.GetSkill("Remove Trap").Cap),
        )
        self.skillbar.SetX(365)
        self.skillbar.SetY(220)
        self.gump1.Add(self.skillbar)

        self.l_skillfraction = API.Gumps.CreateGumpTTFLabel(
            f"{float(API.GetSkill('Remove Trap').Value):.1f}"
            + "/"
            + str(API.GetSkill("Remove Trap").Cap),
            18,
            "#FFFFFF",
            "alagard",
        )
        self.l_skillfraction.SetX(425)
        self.l_skillfraction.SetY(240)
        self.gump1.Add(self.l_skillfraction)

        self.l_ttime = API.Gumps.CreateGumpTTFLabel("Time Elapsed:", 18, "#FFFFFF", "alagard")
        self.l_ttime.SetX(365)
        self.l_ttime.SetY(285)
        self.gump1.Add(self.l_ttime)

        self.l_tdisarm = API.Gumps.CreateGumpTTFLabel(
            "Disarmed Trap #0 in 0s", 18, "#FFFFFF", "alagard"
        )
        self.l_tdisarm.SetX(365)
        self.l_tdisarm.SetY(310)
        self.gump1.Add(self.l_tdisarm)

        self.l_mean = API.Gumps.CreateGumpTTFLabel(
            "Avg disarm time:", 18, "#FFFFFF", "alagard"
        )
        self.l_mean.SetX(365)
        self.l_mean.SetY(335)
        self.gump1.Add(self.l_mean)

        # --- Pause / Resume & Stop Buttons ---
        self.btn_pause = API.Gumps.CreateSimpleButton("Pause", 100, 24)
        self.btn_pause.SetPos(365, 372)
        self.gump1.Add(self.btn_pause)
        API.Gumps.AddControlOnClick(self.btn_pause, self.on_pause_click)

        self.btn_stop = API.Gumps.CreateSimpleButton("Stop", 100, 24)
        self.btn_stop.SetPos(480, 372)
        self.gump1.Add(self.btn_stop)
        API.Gumps.AddControlOnClick(self.btn_stop, self.on_stop_click)

        self.gump1.LayerOrder = self.gump1.LayerOrder.__class__.Over
        API.Gumps.AddGump(self.gump1)

    def on_pause_click(self):
        global PAUSED
        PAUSED = not PAUSED
        if PAUSED:
            self.btn_pause.Text = "Resume"
            self.l_move.SetText("Status: PAUSED")
            API.SysMsg("Remove Trap Trainer: PAUSED", 48)
        else:
            self.btn_pause.Text = "Pause"
            self.l_move.SetText("Status: Resuming...")
            API.SysMsg("Remove Trap Trainer: RESUMED", 68)

    def on_stop_click(self):
        global STOP_SCRIPT
        STOP_SCRIPT = True
        self.l_move.SetText("Status: Stopping...")
        API.SysMsg("Remove Trap Trainer: STOPPED", 38)
        cleanup_and_exit()

    def updateBox(self, index, BHue=None, text=None, THue=None, BAlpha=None):
        if not self.IsValid:
            return
        if index < 0 or index >= len(self.boxlist):
            return
        if BHue is not None:
            self.boxlist[index].Hue = BHue
        if text is not None:
            self.textlist[index].SetText(text)
        if THue is not None:
            self.textlist[index].Hue = THue
        if BAlpha is not None:
            self.boxlist[index].Alpha = BAlpha

    def updateText(
        self,
        size=None,
        attempt=None,
        path=None,
        move=None,
        skilltime=None,
        timeelapsed=None,
        disarm_count=None,
        disarm_time=None,
        mean=None,
    ):
        if not self.IsValid:
            return

        if size is not None:
            self.l_size.SetText(str(size) + "x" + str(size))
        if attempt is not None:
            self.l_attempt.SetText("Attempt #" + str(attempt))
        if path is not None:
            self.l_path.SetText("Path: " + str(path))
        if move is not None and not PAUSED:
            self.l_move.SetText("Moving: " + str(move))
        if skilltime is not None:
            h = round(float(skilltime) // 3600)
            m = round((float(skilltime) % 3600) // 60)
            s = round(float(skilltime) % 60)
            self.l_skill.SetText(
                "Time to Max: " + str(h) + "h " + str(m) + "m " + str(s) + "s"
            )
        if timeelapsed is not None:
            h = timeelapsed // 3600
            m = (timeelapsed % 3600) // 60
            s = timeelapsed % 60
            self.l_ttime.SetText(
                "Time Elapsed: " + str(h) + "h " + str(m) + "m " + str(s) + "s"
            )
        if (disarm_count and disarm_time) is not None:
            self.l_tdisarm.SetText(
                "Disarmed Trap #" + str(disarm_count) + " in " + str(disarm_time) + "s"
            )
        if mean is not None:
            self.l_mean.SetText(f"Avg disarm time: {mean:.2f}s")
        self.l_skillfraction.SetText(
            f"{float(API.GetSkill('Remove Trap').Value):.1f}"
            + "/"
            + str(API.GetSkill("Remove Trap").Cap)
        )
        self.skillbar.SetProgress(
            API.GetSkill("Remove Trap").Value, API.GetSkill("Remove Trap").Cap
        )

    def reset(self, size):
        if not self.IsValid:
            return
        if size == 5:
            for i in range(25):
                self.updateBox(i, BHue=1, text="?", THue=931, BAlpha=1)
        if size == 4:
            for i in range(25):
                self.updateBox(i, BHue=1, text="?", THue=931, BAlpha=1)
            for i in range(0, 5):
                self.updateBox(20 + 1 * i, None, "", BAlpha=0)
                self.updateBox(4 + 5 * i, None, "", BAlpha=0)
        if size == 3:
            for i in range(25):
                self.updateBox(i, BHue=1, text="?", THue=931, BAlpha=1)
            for i in range(0, 5):
                for i2 in range(0, 2):
                    self.updateBox(15 + 5 * i2 + 1 * i, None, "", BAlpha=0)
                    self.updateBox(3 + 1 * i2 + 5 * i, None, "", BAlpha=0)


# Solutions
known_solutions_3x3 = [
    [Dir.Down, Dir.Right, Dir.Right, Dir.Down],
    [Dir.Down, Dir.Right, Dir.Down, Dir.Right],
    [Dir.Down, Dir.Down, Dir.Right, Dir.Right],
    [Dir.Down, Dir.Down, Dir.Right, Dir.Up, Dir.Up, Dir.Right, Dir.Down, Dir.Down],
    [Dir.Right, Dir.Right, Dir.Down, Dir.Down],
    [Dir.Right, Dir.Down, Dir.Left, Dir.Down, Dir.Right, Dir.Right],
    [Dir.Right, Dir.Down, Dir.Right, Dir.Down],
    [Dir.Right, Dir.Down, Dir.Down, Dir.Right],
]

known_solutions_4x4 = [
    [Dir.Down, Dir.Right, Dir.Down, Dir.Right, Dir.Right, Dir.Down],
    [Dir.Down, Dir.Right, Dir.Right, Dir.Up, Dir.Right, Dir.Down, Dir.Down, Dir.Down],
    [Dir.Down, Dir.Right, Dir.Right, Dir.Right, Dir.Down, Dir.Down],
    [Dir.Down, Dir.Down, Dir.Right, Dir.Right, Dir.Up, Dir.Up, Dir.Right, Dir.Down, Dir.Down, Dir.Down],
    [Dir.Down, Dir.Down, Dir.Right, Dir.Up, Dir.Right, Dir.Right, Dir.Down, Dir.Down],
    [Dir.Down, Dir.Down, Dir.Down, Dir.Right, Dir.Right, Dir.Right],
    [Dir.Right, Dir.Down, Dir.Right, Dir.Right, Dir.Down, Dir.Down],
    [Dir.Right, Dir.Down, Dir.Left, Dir.Down, Dir.Right, Dir.Right, Dir.Down, Dir.Right],
    [Dir.Right, Dir.Down, Dir.Left, Dir.Down, Dir.Down, Dir.Right, Dir.Right, Dir.Right],
    [Dir.Right, Dir.Right, Dir.Down, Dir.Right, Dir.Down, Dir.Down],
    [Dir.Right, Dir.Right, Dir.Right, Dir.Down, Dir.Down, Dir.Down],
    [Dir.Right, Dir.Right, Dir.Right, Dir.Down, Dir.Left, Dir.Left, Dir.Left, Dir.Down, Dir.Right, Dir.Right, Dir.Right, Dir.Down],
]

known_solutions_5x5 = [
    [Dir.Down, Dir.Down, Dir.Down, Dir.Down, Dir.Right, Dir.Right, Dir.Right, Dir.Right],
    [Dir.Down, Dir.Down, Dir.Right, Dir.Right, Dir.Right, Dir.Up, Dir.Left, Dir.Left, Dir.Up, Dir.Right, Dir.Right, Dir.Right, Dir.Down, Dir.Down, Dir.Down, Dir.Down],
    [Dir.Down, Dir.Down, Dir.Right, Dir.Down, Dir.Right, Dir.Right, Dir.Down, Dir.Right],
    [Dir.Down, Dir.Right, Dir.Down, Dir.Down, Dir.Down, Dir.Right, Dir.Up, Dir.Up, Dir.Up, Dir.Right, Dir.Right, Dir.Down, Dir.Down, Dir.Down],
    [Dir.Down, Dir.Right, Dir.Down, Dir.Right, Dir.Right, Dir.Down, Dir.Right, Dir.Down],
    [Dir.Down, Dir.Right, Dir.Right, Dir.Up, Dir.Right, Dir.Right, Dir.Down, Dir.Down, Dir.Down, Dir.Down],
    [Dir.Right, Dir.Down, Dir.Left, Dir.Down, Dir.Down, Dir.Right, Dir.Right, Dir.Up, Dir.Up, Dir.Right, Dir.Right, Dir.Down, Dir.Down, Dir.Down],
    [Dir.Right, Dir.Down, Dir.Left, Dir.Down, Dir.Right, Dir.Right, Dir.Down, Dir.Right, Dir.Right, Dir.Down],
    [Dir.Right, Dir.Down, Dir.Right, Dir.Right, Dir.Down, Dir.Left, Dir.Down, Dir.Right, Dir.Right, Dir.Down],
    [Dir.Right, Dir.Right, Dir.Right, Dir.Right, Dir.Down, Dir.Down, Dir.Down, Dir.Down],
    [Dir.Right, Dir.Right, Dir.Right, Dir.Right, Dir.Down, Dir.Down, Dir.Left, Dir.Left, Dir.Down, Dir.Down, Dir.Right, Dir.Right],
    [Dir.Right, Dir.Right, Dir.Down, Dir.Right, Dir.Right, Dir.Down, Dir.Left, Dir.Left, Dir.Left, Dir.Left, Dir.Down, Dir.Down, Dir.Right, Dir.Right, Dir.Right, Dir.Right],
]


def dir_to_str(direction):
    if direction == Dir.Up:
        return "^"
    if direction == Dir.Right:
        return ">"
    if direction == Dir.Down:
        return "v"
    if direction == Dir.Left:
        return "<"
    return "Unknown"


def dir_list_to_str(directions):
    return "".join([dir_to_str(d) for d in directions])


def dir_to_box(direction):
    if direction == Dir.Up:
        return -5
    if direction == Dir.Right:
        return 1
    if direction == Dir.Down:
        return 5
    if direction == Dir.Left:
        return -1
    return 0


def open_trap(serial):
    while check_pause_and_stop():
        API.UseSkill("Remove Trap")
        if API.WaitForTarget("Neutral", 1):
            break
        if not smart_pause(1):
            return 0
    if not check_pause_and_stop():
        return 0
    API.Target(serial)
    return wait_for_remove_trap_gump()


def wait_for_remove_trap_gump():
    trap_open_time = time.time()
    while check_pause_and_stop():
        current_time = time.time()
        gump_id = API.HasGump()
        if API.GumpContains("Trap", gump_id):
            return gump_id
        if current_time - trap_open_time > 5:
            API.SysMsg("Gump not found.", 33)
            return 0
        if not smart_pause(pause):
            return 0
    return 0


def calculate_trap_size(gump_id):
    raw = API.GetGump(gump_id).PacketGumpText
    diamond_count = len(re.findall(r"9720", raw))
    if diamond_count <= 7:
        return 3
    elif diamond_count < 23:
        return 4
    else:
        return 5


def setup_board_ui(ui, size):
    ui.reset(size)
    ui.updateBox(0, 69, "S", 1)
    if size == 5:
        ui.updateBox(24, 69, "E", 1)
    elif size == 4:
        ui.updateBox(18, 69, "E", 1)
    elif size == 3:
        ui.updateBox(12, 69, "E", 1)


def play_game(gump_id, size, trap_serial, ui):
    path = []
    failedDirections = []
    currentbox = 0
    skip_known_solutions = False

    setup_board_ui(ui, size)

    attempt = MoveResult.ValidTry
    TryDirection = Dir.Invalid

    for SafeCounter in range(0, 50):
        if not check_pause_and_stop():
            return False

        ui.updateText(attempt=str(SafeCounter))

        if not skip_known_solutions:
            solutionFitness, foundSolution = calculate_path_fitness(size, path)
        else:
            solutionFitness, foundSolution = 0, []

        if solutionFitness > 0:
            solution_failed = False
            for i in range(len(path), len(foundSolution)):
                if not check_pause_and_stop():
                    return False

                TryDirection = foundSolution[i]
                attempt = move_to(gump_id, TryDirection, ui)
                next_box = currentbox + dir_to_box(TryDirection)

                if attempt == MoveResult.Disarmed:
                    path.append(TryDirection)
                    ui.reset(size)
                    return True

                if attempt == MoveResult.ValidTry:
                    currentbox = next_box
                    path.append(TryDirection)
                    failedDirections.clear()
                    ui.updateBox(currentbox, 68, "")
                    ui.updateText(path=dir_list_to_str(path))
                    continue

                if attempt == MoveResult.WrongTry:
                    ui.updateBox(next_box, 33, "X", 1)
                    failedDirections.append(TryDirection)
                    skip_known_solutions = True
                    solution_failed = True
                    API.SysMsg("Stored solution mismatched; switching to live pathfinder.", 33)

                    if not smart_pause(10.0):
                        return False

                    new_gump = open_trap(trap_serial)
                    if not new_gump:
                        return False
                    gump_id = new_gump

                    # Replay verified steps so the trap is back at currentbox
                    currentbox = 0
                    setup_board_ui(ui, size)
                    for step in path:
                        if not check_pause_and_stop():
                            return False
                        check = move_to(gump_id, step, ui)
                        if check != MoveResult.ValidTry:
                            return False
                        currentbox += dir_to_box(step)
                        ui.updateBox(currentbox, 68, "")
                    break

                if attempt == MoveResult.SomethingWentWrong:
                    return False

            if solution_failed:
                attempt = MoveResult.ValidTry
                continue

        else:
            if attempt == MoveResult.WrongTry:
                currentbox = 0
                setup_board_ui(ui, size)
                for step in path:
                    if not check_pause_and_stop():
                        return False
                    check = move_to(gump_id, step, ui)
                    if check != MoveResult.ValidTry:
                        return False
                    currentbox += dir_to_box(step)
                    ui.updateBox(currentbox, 68, "")

            TryDirection = next_direction(size, path, failedDirections)
            if TryDirection == Dir.Invalid:
                API.SysMsg("No valid moves left; resetting trap attempt.", 33)
                return False

            attempt = move_to(gump_id, TryDirection, ui)
            next_box = currentbox + dir_to_box(TryDirection)

            pathString = dir_list_to_str(path)
            ui.updateText(path=pathString)

            if attempt == MoveResult.Disarmed:
                path.append(TryDirection)
                ui.reset(size)
                return True

            if attempt == MoveResult.WrongTry:
                failedDirections.append(TryDirection)
                ui.updateBox(next_box, 33, "X", 1)

                if not smart_pause(10.0):
                    return False

                new_gump = open_trap(trap_serial)
                if not new_gump:
                    return False
                gump_id = new_gump
                continue

            if attempt == MoveResult.ValidTry:
                currentbox = next_box
                path.append(TryDirection)
                failedDirections.clear()
                ui.updateBox(currentbox, 68, "")
                continue

            if attempt == MoveResult.SomethingWentWrong:
                return False

    API.SysMsg("Failed: Too many tries.", 33)
    return True


def move_to(gump_id, direction, ui):
    if direction == Dir.Invalid:
        return MoveResult.SomethingWentWrong
    if not check_pause_and_stop():
        return MoveResult.SomethingWentWrong
    API.ClearJournal()
    ui.updateText(move=dir_to_str(direction))
    API.ReplyGump(direction, gump_id)
    for i in range(50):
        if API.InJournal("successfully disarm"):
            return MoveResult.Disarmed
        if API.InJournal("fail to disarm the trap"):
            return MoveResult.WrongTry
        if bool(API.HasGump(gump_id)):
            return MoveResult.ValidTry
        if not smart_pause(0.25):
            return MoveResult.SomethingWentWrong
    wait_for_remove_trap_gump()
    API.CloseGump(gump_id)
    return MoveResult.SomethingWentWrong


def next_direction(size, prev, failed):
    row, col = 0, 0
    for step in prev:
        if step == Dir.Up:
            row -= 1
        elif step == Dir.Down:
            row += 1
        elif step == Dir.Left:
            col -= 1
        elif step == Dir.Right:
            col += 1
        if row < 0 or row >= size or col < 0 or col >= size:
            API.SysMsg("NextDirection failed: out of bounds", 33)
            return Dir.Invalid

    last = prev[-1] if prev else Dir.Invalid
    options = []
    if col < size - 1 and last != Dir.Left:
        options.append(Dir.Right)
    if row < size - 1 and last != Dir.Up:
        options.append(Dir.Down)
    if col > 0 and last != Dir.Right:
        options.append(Dir.Left)
    if row > 0 and last != Dir.Down:
        options.append(Dir.Up)

    options = [d for d in options if d not in failed]
    if not options:
        return Dir.Invalid
    if len(options) == 2:
        if Dir.Up in options and Dir.Down in options:
            return Dir.Down
        if Dir.Left in options and Dir.Right in options:
            return Dir.Right

    return calculate_best_next(size, prev, options)


def calculate_path_fitness(size, path):
    pathSolution = []
    available_solutions = []
    if size == 3:
        available_solutions = known_solutions_3x3
    elif size == 4:
        available_solutions = known_solutions_4x4
    elif size == 5:
        available_solutions = known_solutions_5x5

    cntMatch = 0
    strPath = dir_list_to_str(path)

    for solution in available_solutions:
        strSolution = dir_list_to_str(solution)
        if strSolution.startswith(strPath):
            cntMatch += 1
            pathSolution = solution

    if cntMatch == 0 or cntMatch > 1:
        return 0, []

    fitness = len(path) / len(pathSolution) * 100
    return fitness, pathSolution


def calculate_best_next(size, current_path, options):
    if len(current_path) < 2:
        return options[0]
    if size == 3:
        known = known_solutions_3x3
    elif size == 4:
        known = known_solutions_4x4
    elif size == 5:
        known = known_solutions_5x5
    else:
        return Dir.Invalid

    path_str = dir_list_to_str(current_path)
    for solution in known:
        if dir_list_to_str(solution).startswith(path_str):
            if len(solution) > len(current_path):
                next_dir = solution[len(current_path)]
                if next_dir in options:
                    return next_dir
            break
    return options[0]


# MAIN LOOP
def run():
    global ACTIVE_UI
    API.SysMsg("Select the trap to disarm.", 88)
    trap_serial = API.RequestTarget(10)
    if not trap_serial or trap_serial == 0:
        API.SysMsg("No trap selected. Stopping.", 32)
        return

    ui = None
    counter = 0
    start_time = time.time()
    starting_skill = API.GetSkill("Remove Trap").Value
    skill_time_remaining = None

    try:
        while check_pause_and_stop():
            trap_time = time.time()

            # Check if skill cap has been reached
            skill_obj = API.GetSkill("Remove Trap")
            if AUTO_STOP_AT_CAP and skill_obj.Value >= skill_obj.Cap:
                API.SysMsg(f"Remove Trap reached cap ({skill_obj.Value}/{skill_obj.Cap})! Stopping.", 68)
                break

            gump_id = open_trap(trap_serial)
            if not gump_id:
                continue

            size = calculate_trap_size(gump_id)
            if ui is None:
                ui = CircuitUI(gump_id)
                ACTIVE_UI = ui
            ui.updateText(size=size)

            if not play_game(gump_id, size, trap_serial, ui):
                if STOP_SCRIPT or API.StopRequested:
                    break
                continue

            # 10 second pause for successful disarms (responsive to Pause/Stop)
            if not smart_pause(10.0):
                break

            elapsed = time.time() - trap_time
            total_time = time.time() - start_time

            counter += 1
            avg = round(total_time / counter, 2)

            current_skill = API.GetSkill("Remove Trap").Value
            if int(total_time) > 0:
                gain_rate = (current_skill - starting_skill) / int(total_time)
                if gain_rate != 0:
                    skill_time_remaining = (
                        API.GetSkill("Remove Trap").Cap - current_skill
                    ) / gain_rate

            ui.updateText(
                None,
                None,
                None,
                None,
                skill_time_remaining,
                int(total_time),
                counter,
                int(elapsed),
                avg,
            )
    finally:
        cleanup_and_exit()


run()