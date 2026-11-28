"""Music database TUI using curses (Linux / macOS).

On Windows install the shim first:  pip install windows-curses
"""

import sys

try:
    import curses
except ModuleNotFoundError:
    sys.exit(
        "\nERROR: The 'curses' module is not available.\n"
        "On Windows, install the required package first:\n\n"
        "    pip install windows-curses\n"
    )

import login
import db

##################
# color pair IDs #
##################
C_NORMAL = 1
C_TITLE = 2
C_SEL = 3
C_SBAR_OK = 4
C_SBAR_ER = 5
C_BORDER = 6
C_FIELD = 7
C_HEADER = 8
C_BTN = 9
C_BTN_F = 10
C_DIM = 11


def _init_colors():
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(C_NORMAL,  curses.COLOR_WHITE,  curses.COLOR_BLUE)
    curses.init_pair(C_TITLE,   curses.COLOR_YELLOW, curses.COLOR_BLUE)
    curses.init_pair(C_SEL,     curses.COLOR_BLACK,  curses.COLOR_CYAN)
    curses.init_pair(C_SBAR_OK, curses.COLOR_BLACK,  curses.COLOR_GREEN)
    curses.init_pair(C_SBAR_ER, curses.COLOR_WHITE,  curses.COLOR_RED)
    curses.init_pair(C_BORDER,  curses.COLOR_CYAN,   curses.COLOR_BLUE)
    curses.init_pair(C_FIELD,   curses.COLOR_WHITE,  curses.COLOR_BLACK)
    curses.init_pair(C_HEADER,  curses.COLOR_BLACK,  curses.COLOR_WHITE)
    curses.init_pair(C_BTN,     curses.COLOR_BLACK,  curses.COLOR_WHITE)
    curses.init_pair(C_BTN_F,   curses.COLOR_BLACK,  curses.COLOR_CYAN)
    curses.init_pair(C_DIM,     curses.COLOR_BLACK,  curses.COLOR_BLUE)


#############################
# low-level drawing helpers #
#############################

def _put(win, y, x, text, attr, w=None):
    """Write text clipped to w characters and window bounds."""
    mh, mw = win.getmaxyx()
    avail = (w if w is not None else mw - x)
    avail = min(avail, mw - x)
    if avail <= 0 or y < 0 or y >= mh:
        return
    try:
        win.addstr(y, x, text[:avail], attr)
    except curses.error:
        pass


def _box(win):
    win.attron(curses.color_pair(C_BORDER))
    win.box()
    win.attroff(curses.color_pair(C_BORDER))


def _status(stdscr, msg, error=False):
    h, w = stdscr.getmaxyx()
    attr = curses.color_pair(C_SBAR_ER if error else C_SBAR_OK)
    try:
        stdscr.addstr(h - 1, 0, msg[:w - 1].ljust(w - 1), attr)
    except curses.error:
        pass


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _new_centered(stdscr, h, w):
    """Create a new window centered on stdscr. Returns (win, top_y, left_x)."""
    sh, sw = stdscr.getmaxyx()
    y = max(0, (sh - h) // 2)
    x = max(0, (sw - w) // 2)
    win = curses.newwin(h, w, y, x)
    win.bkgd(' ', curses.color_pair(C_NORMAL))
    return win, y, x


#############################################
# single-line text field with basic editing #
#############################################

class Field:
    def __init__(self, value='', max_len=80, secret=False):
        self.value = value
        self.max_len = max_len
        self.secret = secret
        self.cursor = len(value)

    def _display(self):
        return '*' * len(self.value) if self.secret else self.value

    def handle(self, ch):
        if ch in (curses.KEY_BACKSPACE, 127, 8):
            if self.cursor > 0:
                self.value = self.value[:self.cursor - 1] + self.value[self.cursor:]
                self.cursor -= 1
        elif ch == curses.KEY_DC:
            if self.cursor < len(self.value):
                self.value = self.value[:self.cursor] + self.value[self.cursor + 1:]
        elif ch == curses.KEY_LEFT:
            self.cursor = max(0, self.cursor - 1)
        elif ch == curses.KEY_RIGHT:
            self.cursor = min(len(self.value), self.cursor + 1)
        elif ch == curses.KEY_HOME:
            self.cursor = 0
        elif ch == curses.KEY_END:
            self.cursor = len(self.value)
        elif 32 <= ch <= 126:
            if len(self.value) < self.max_len:
                self.value = self.value[:self.cursor] + chr(ch) + self.value[self.cursor:]
                self.cursor += 1

    def draw(self, win, y, x, width, focused):
        """Draw field; returns the x offset of the cursor within the field."""
        attr = curses.color_pair(C_FIELD)
        if focused:
            attr |= curses.A_BOLD
        disp = self._display()
        start = max(0, self.cursor - width + 1)
        vis = disp[start:start + width]
        _put(win, y, x, vis.ljust(width), attr, width)
        return x + (self.cursor - start)


#########################################
# modal dialogs (block until dismissed) #
#########################################

def alert(stdscr, title, message, error=False):
    """Simple OK dialog."""
    lines = message.split('\n')
    sh, sw = stdscr.getmaxyx()
    bw = min(sw - 4, max(len(title) + 6,
                         max(len(l) for l in lines) + 6, 34))
    bh = len(lines) + 5
    win, _, _ = _new_centered(stdscr, bh, bw)
    _box(win)
    _put(win, 0, (bw - len(title) - 2) // 2,
         f' {title} ', curses.color_pair(C_TITLE) | curses.A_BOLD)
    for i, line in enumerate(lines):
        _put(win, i + 1, 2, line,
             curses.color_pair(C_SBAR_ER if error else C_NORMAL))
    ok = '[ OK ]'
    _put(win, bh - 2, (bw - len(ok)) // 2, ok,
         curses.color_pair(C_BTN_F) | curses.A_BOLD)
    curses.curs_set(0)
    win.refresh()
    while stdscr.getch() not in (10, 13, ord(' '), 27):
        pass
    curses.curs_set(1)
    del win
    stdscr.touchwin()
    stdscr.refresh()


def confirm(stdscr, title, message):
    """Show a Yes/No dialog, return True if Yes was chosen"""
    lines = message.split('\n')
    sh, sw = stdscr.getmaxyx()
    bw = min(sw - 4, max(len(title) + 6,
                         max(len(l) for l in lines) + 6, 42))
    bh = len(lines) + 6
    win, _, _ = _new_centered(stdscr, bh, bw)
    _box(win)
    _put(win, 0, (bw - len(title) - 2) // 2,
         f' {title} ', curses.color_pair(C_TITLE) | curses.A_BOLD)
    for i, line in enumerate(lines):
        _put(win, i + 1, 2, line, curses.color_pair(C_NORMAL))
    choice = 0
    curses.curs_set(0)
    while True:
        for idx, lbl in enumerate(['[ Yes ]', '[  No ]']):
            attr = curses.color_pair(C_BTN_F) | curses.A_BOLD \
                   if idx == choice else curses.color_pair(C_BTN)
            _put(win, bh - 2, 6 + idx * 14, lbl, attr)
        win.refresh()
        ch = stdscr.getch()
        if ch in (curses.KEY_LEFT, curses.KEY_RIGHT, 9):
            choice ^= 1
        elif ch in (10, 13):
            break
        elif ch in (27, ord('n'), ord('N')):
            choice = 1
            break
        elif ch in (ord('y'), ord('Y')):
            choice = 0
            break
    curses.curs_set(1)
    del win
    stdscr.touchwin()
    stdscr.refresh()
    return choice == 0


def genre_picker(stdscr, genre_list, selected_genres):
    """Show the genre picker, return the updated selection"""
    sh, sw = stdscr.getmaxyx()
    bw = min(44, sw - 4)
    bh = min(len(genre_list) + 6, sh - 4)
    list_h = bh - 6
    win, _, _ = _new_centered(stdscr, bh, bw)

    selected = set(selected_genres)
    cursor = 0
    offset = 0
    curses.curs_set(0)

    while True:
        win.erase()
        _box(win)
        _put(win, 0, (bw - 16) // 2, ' Select Genres ',
             curses.color_pair(C_TITLE) | curses.A_BOLD)
        hint = 'Space=toggle  Enter=OK  Esc=cancel'
        _put(win, bh - 2, max(2, (bw - len(hint)) // 2), hint,
             curses.color_pair(C_BORDER))

        for i in range(list_h):
            gi = i + offset
            if gi >= len(genre_list):
                break
            g = genre_list[gi]
            mark = '[x]' if g in selected else '[ ]'
            attr = curses.color_pair(C_SEL) | curses.A_BOLD \
                   if gi == cursor else curses.color_pair(C_NORMAL)
            _put(win, i + 2, 2, f'{mark} {g}', attr, bw - 4)

        win.refresh()
        ch = stdscr.getch()

        if ch == curses.KEY_UP and cursor > 0:
            cursor -= 1
            if cursor < offset:
                offset = cursor
        elif ch == curses.KEY_DOWN and cursor < len(genre_list) - 1:
            cursor += 1
            if cursor >= offset + list_h:
                offset = cursor - list_h + 1
        elif ch == ord(' '):
            g = genre_list[cursor]
            if g in selected:
                selected.discard(g)
            else:
                selected.add(g)
        elif ch in (10, 13):
            break
        elif ch == 27:
            selected = set(selected_genres)
            break

    curses.curs_set(1)
    del win
    stdscr.touchwin()
    stdscr.refresh()
    return [g for g in genre_list if g in selected]


def artist_lookup_popup(stdscr, pattern):
    """Search for artists matching pattern and let the user pick one"""
    artists, error = db.search_artists(pattern)
    if error:
        alert(stdscr, 'Error', error, error=True)
        return None
    if not artists:
        alert(stdscr, 'No Results', f'No artists found matching "{pattern}".')
        return None

    names = [a[1] for a in artists]
    sh, sw = stdscr.getmaxyx()
    bw = min(54, sw - 4)
    bh = min(len(names) + 6, sh - 4)
    list_h = bh - 6
    win, _, _ = _new_centered(stdscr, bh, bw)

    cursor = 0
    offset = 0
    result = None
    curses.curs_set(0)

    while True:
        win.erase()
        _box(win)
        _put(win, 0, (bw - 24) // 2, ' Artist Search Results ',
             curses.color_pair(C_TITLE) | curses.A_BOLD)
        _put(win, bh - 2, 2, 'Enter=select  Esc=cancel',
             curses.color_pair(C_BORDER))

        for i in range(list_h):
            ni = i + offset
            if ni >= len(names):
                break
            attr = curses.color_pair(C_SEL) | curses.A_BOLD \
                   if ni == cursor else curses.color_pair(C_NORMAL)
            _put(win, i + 2, 2, names[ni], attr, bw - 4)

        win.refresh()
        ch = stdscr.getch()

        if ch == curses.KEY_UP and cursor > 0:
            cursor -= 1
            if cursor < offset:
                offset = cursor
        elif ch == curses.KEY_DOWN and cursor < len(names) - 1:
            cursor += 1
            if cursor >= offset + list_h:
                offset = cursor - list_h + 1
        elif ch in (10, 13):
            result = names[cursor]
            break
        elif ch == 27:
            break

    curses.curs_set(1)
    del win
    stdscr.touchwin()
    stdscr.refresh()
    return result


################
# login screen #
################

def login_screen(stdscr):
    """Show the login screen, return False if the user quits"""
    fields = [Field(), Field(secret=True)]
    labels = ['Username:', 'Password:']
    focus = 0  # 0=username, 1=password, 2=Login, 3=Quit
    status = 'Tab or arrow keys to navigate, Enter to confirm.'
    is_err = False

    bw, bh = 46, 13

    while True:
        # Paint background first
        stdscr.bkgd(' ', curses.color_pair(C_NORMAL))
        stdscr.erase()
        _status(stdscr, status, is_err)
        stdscr.noutrefresh()

        sh, sw = stdscr.getmaxyx()
        by = max(0, (sh - bh) // 2)
        bx = max(0, (sw - bw) // 2)

        win = curses.newwin(bh, min(bw, sw - 2), by, bx)
        win.bkgd(' ', curses.color_pair(C_NORMAL))
        _box(win)

        actual_bw = min(bw, sw - 2)
        title = ' Music Database Login '
        _put(win, 0, (actual_bw - len(title)) // 2, title,
             curses.color_pair(C_TITLE) | curses.A_BOLD)

        lx = 2
        fx = 13
        fw = actual_bw - fx - 3

        cursor_abs = (by + 2, bx + fx)
        for i, (lbl, fld) in enumerate(zip(labels, fields)):
            row = 2 + i * 3
            _put(win, row, lx, lbl, curses.color_pair(C_NORMAL))
            cx = fld.draw(win, row, fx, fw, focus == i)
            if focus == i:
                cursor_abs = (by + row, bx + _clamp(cx, fx, fx + fw - 1))

        btns = ['[ Login ]', '[ Quit ]']
        btn_y = bh - 3
        btn_x = [6, actual_bw // 2 + 2]
        for i, (lbl, bxp) in enumerate(zip(btns, btn_x)):
            attr = curses.color_pair(C_BTN_F) | curses.A_BOLD \
                   if focus == i + 2 else curses.color_pair(C_BTN)
            _put(win, btn_y, bxp, lbl, attr)

        hint = 'Tab/↑↓=navigate  Enter=select'
        _put(win, bh - 1, max(1, (actual_bw - len(hint)) // 2), hint,
             curses.color_pair(C_BORDER))

        win.noutrefresh()

        if focus < 2:
            curses.curs_set(1)
            try:
                curses.setsyx(*cursor_abs)
            except curses.error:
                pass
        else:
            curses.curs_set(0)

        curses.doupdate()

        ch = stdscr.getch()
        del win

        if ch in (9, curses.KEY_DOWN):
            focus = (focus + 1) % 4
        elif ch == curses.KEY_UP:
            focus = (focus - 1) % 4
        elif ch == 27:
            return False
        elif ch in (10, 13):
            if focus == 3:  # Quit
                return False
            if focus in (1, 2):  # Enter on password field or Login button
                u = fields[0].value.strip()
                p = fields[1].value
                if not u or not p:
                    status = 'Please enter both username and password.'
                    is_err = True
                    continue
                ok, error = login.login(u, p, u)
                if ok:
                    curses.curs_set(1)
                    return True
                status = f'Login failed: {error}'
                is_err = True
            else:
                # Enter on a text field just advances focus
                focus = (focus + 1) % 4
        else:
            if focus < 2:
                fields[focus].handle(ch)
                is_err = False
                status = ''


###########################
# search / results screen #
###########################

S_KEYS = ['title', 'artist', 'year', 'genre']
S_LABELS = ['Title:', 'Artist:', 'Year:', 'Genre:']
COL_W = [30, 22, 6, 24]  # results table column widths


def search_screen(stdscr, genres):
    """Show the search screen, return the chosen action and album data"""
    s_fields = {k: Field(max_len=60) for k in S_KEYS}
    s_fields['year'].max_len = 4
    exact = False
    rows = []
    sel = -1
    list_off = 0
    area = 'fields'  # 'fields', 'results', or 'buttons'
    f_idx = 0  # index within search fields (0-3), or 4 for the exact-match toggle
    b_idx = 0  # index within action buttons
    status = 'Enter search criteria and press Enter or F5 to search.'
    is_err = False
    BTNS = ['Add New (a)', 'Edit (e)', 'Delete (d)', 'Quit (q)']

    def do_search():
        nonlocal rows, sel, list_off, status, is_err
        crit = {}
        for k in ('title', 'artist', 'genre'):
            v = s_fields[k].value.strip()
            if v:
                crit[k] = v
        y = s_fields['year'].value.strip()
        if y:
            try:
                crit['year'] = int(y)
            except ValueError:
                status = 'Year must be a number.'
                is_err = True
                return
        result, error = db.search_albums(crit, exact)
        if error:
            status = f'Search error: {error}'
            is_err = True
            rows = []
        else:
            rows = result or []
            status = f'{len(rows)} result(s) found.'
            is_err = False
        sel = -1
        list_off = 0

    while True:
        stdscr.bkgd(' ', curses.color_pair(C_NORMAL))
        stdscr.erase()
        _status(stdscr, status, is_err)
        sh, sw = stdscr.getmaxyx()

        # criteria box
        crit_h = 8
        crit_w = sw - 2
        crit_win = curses.newwin(crit_h, crit_w, 0, 1)
        crit_win.bkgd(' ', curses.color_pair(C_NORMAL))
        _box(crit_win)
        _put(crit_win, 0, 2, ' Search Criteria ',
             curses.color_pair(C_TITLE) | curses.A_BOLD)

        # Two-column layout: title/year on row 2, artist/genre on row 4
        half = crit_w // 2
        positions = [
            (2, 2,       10,           half - 13),
            (4, 2,       10,           half - 13),
            (2, half,    half + 7,     crit_w - half - 10),
            (4, half,    half + 7,     crit_w - half - 10),
        ]

        cur_pos = None
        for fi, key in enumerate(S_KEYS):
            fy, lx, fx, fw = positions[fi]
            fw = max(fw, 8)
            _put(crit_win, fy, lx, S_LABELS[fi], curses.color_pair(C_NORMAL))
            cx = s_fields[key].draw(crit_win, fy, fx, fw,
                                    area == 'fields' and f_idx == fi)
            if area == 'fields' and f_idx == fi:
                cur_pos = (fy, _clamp(cx, fx, fx + fw - 1))

        em_lbl = '[x] Exact match' if exact else '[ ] Exact match'
        em_attr = curses.color_pair(C_BTN_F) | curses.A_BOLD \
                  if (area == 'fields' and f_idx == 4) \
                  else curses.color_pair(C_NORMAL)
        _put(crit_win, 6, 2, em_lbl, em_attr)

        hint = 'F5/Enter=search  Tab=switch area'
        _put(crit_win, 6, max(4, crit_w - len(hint) - 2), hint,
             curses.color_pair(C_BORDER))
        # stdscr must be staged first so sub-windows paint on top of it
        stdscr.noutrefresh()

        crit_win.noutrefresh()

        # results box
        res_top = crit_h + 1
        res_h = sh - res_top - 3
        res_w = sw - 2
        res_win = curses.newwin(res_h, res_w, res_top, 1)
        res_win.bkgd(' ', curses.color_pair(C_NORMAL))
        _box(res_win)
        _put(res_win, 0, 2, ' Results ',
             curses.color_pair(C_TITLE) | curses.A_BOLD)

        hx = 2
        for lbl, cw in zip(['Title', 'Artist', 'Year', 'Genres'], COL_W):
            _put(res_win, 1, hx, lbl.ljust(cw),
                 curses.color_pair(C_HEADER) | curses.A_BOLD, cw)
            hx += cw + 1

        list_h = max(1, res_h - 4)
        for i in range(list_h):
            ri = i + list_off
            if ri >= len(rows):
                break
            row = rows[ri]
            cells = [str(row[1]), str(row[2]), str(row[3]), str(row[4])]
            is_sel = ri == sel
            attr = (curses.color_pair(C_SEL) | curses.A_BOLD) if is_sel \
                   else curses.color_pair(C_NORMAL)
            rx = 2
            for cell, cw in zip(cells, COL_W):
                _put(res_win, i + 2, rx, cell[:cw].ljust(cw), attr, cw)
                rx += cw + 1
        res_win.noutrefresh()

        # action buttons
        btn_y = sh - 3
        btn_win = curses.newwin(2, sw - 2, btn_y, 1)
        btn_win.bkgd(' ', curses.color_pair(C_NORMAL))
        bx_ = 1
        for bi, lbl in enumerate(BTNS):
            can = bi in (0, 3) or sel >= 0
            if area == 'buttons' and b_idx == bi:
                attr = curses.color_pair(C_BTN_F) | curses.A_BOLD
            elif not can:
                attr = curses.color_pair(C_DIM)
            else:
                attr = curses.color_pair(C_BTN)
            label = f'[{lbl}]'
            _put(btn_win, 0, bx_, label, attr)
            bx_ += len(label) + 2
        btn_win.noutrefresh()

        if area == 'fields' and f_idx < 4 and cur_pos:
            curses.curs_set(1)
            try:
                curses.setsyx(1 + cur_pos[0], 1 + cur_pos[1])
            except curses.error:
                pass
        else:
            curses.curs_set(0)

        curses.doupdate()

        ch = stdscr.getch()
        del crit_win, res_win, btn_win

        # global shortcuts
        if ch == curses.KEY_F5:
            do_search()
            area = 'results' if rows else 'fields'
            continue
        if ch == 27:
            return ('quit', None)
        if ch in (ord('q'), ord('Q')):
            return ('quit', None)
        if ch in (ord('a'), ord('A')):
            return ('add', None)
        if ch in (ord('e'), ord('E')) and sel >= 0:
            return ('edit', _row_to_dict(rows[sel]))
        if ch in (ord('d'), ord('D')) and sel >= 0:
            return ('delete', _row_to_dict(rows[sel]))

        # Tab cycles between areas
        if ch == 9:
            if area == 'fields':
                area = 'results'
            elif area == 'results':
                area = 'buttons'
                b_idx = 0
            else:
                area = 'fields'
                f_idx = 0
            continue
        if ch == curses.KEY_BTAB:
            if area == 'fields':
                area = 'buttons'
                b_idx = len(BTNS) - 1
            elif area == 'results':
                area = 'fields'
                f_idx = len(S_KEYS) - 1
            else:
                area = 'results'
            continue

        # area-specific keys
        if area == 'fields':
            if ch in (10, 13):
                do_search()
                area = 'results' if rows else 'fields'
            elif ch == curses.KEY_DOWN:
                f_idx = (f_idx + 1) % (len(S_KEYS) + 1)
            elif ch == curses.KEY_UP:
                f_idx = (f_idx - 1) % (len(S_KEYS) + 1)
            elif f_idx == 4 and ch == ord(' '):
                exact = not exact
            elif f_idx < 4:
                s_fields[S_KEYS[f_idx]].handle(ch)

        elif area == 'results':
            if not rows:
                continue
            if ch == curses.KEY_UP:
                if sel > 0:
                    sel -= 1
                elif sel == -1:
                    sel = len(rows) - 1
                if sel < list_off:
                    list_off = sel
            elif ch == curses.KEY_DOWN:
                sel = min(len(rows) - 1, sel + 1 if sel >= 0 else 0)
                if sel >= list_off + list_h:
                    list_off = sel - list_h + 1
            elif ch in (10, 13) and sel >= 0:
                area = 'buttons'
                b_idx = 1

        elif area == 'buttons':
            if ch in (curses.KEY_LEFT, curses.KEY_UP):
                b_idx = (b_idx - 1) % len(BTNS)
            elif ch in (curses.KEY_RIGHT, curses.KEY_DOWN):
                b_idx = (b_idx + 1) % len(BTNS)
            elif ch in (10, 13):
                if b_idx == 0:
                    return ('add', None)
                elif b_idx == 1:
                    if sel < 0:
                        status = 'Select a result first.'
                        is_err = True
                    else:
                        return ('edit', _row_to_dict(rows[sel]))
                elif b_idx == 2:
                    if sel < 0:
                        status = 'Select a result first.'
                        is_err = True
                    else:
                        return ('delete', _row_to_dict(rows[sel]))
                elif b_idx == 3:
                    return ('quit', None)


def _row_to_dict(row):
    return {
        'album_id': row[0], 'title':  row[1],
        'artist':   row[2], 'year':   row[3],
        'genre':    row[4],
    }


#####################
# add / edit screen #
#####################

def edit_screen(stdscr, is_add, album_data, genres):
    """Show the edit page (for adding or editing), return True if saved"""
    d = album_data or {}
    f_title = Field(str(d.get('title', '')))
    f_year = Field(str(d.get('year', '')), max_len=4)
    f_artist = Field(str(d.get('artist', '')))

    sel_genres = []
    if not is_add and d.get('genre'):
        sel_genres = [g for g in d['genre'].split(', ') if g in genres]

    album_id = None if is_add else d.get('album_id')

    text_fields = [f_title, f_year]
    text_labels = ['Title:', 'Year:']
    if is_add:
        text_fields.append(f_artist)
        text_labels.append('Artist:')
    n_tf = len(text_fields)
    # focus is 0..n_tf-1 for the text fields, n_tf for the genres button,
    # n_tf+1 for Save, and n_tf+2 for Cancel
    focus = 0
    status = 'Tab or arrow keys to navigate, Enter to select.'
    is_err = False

    bw = 62
    bh = n_tf * 3 + 9

    while True:
        stdscr.bkgd(' ', curses.color_pair(C_NORMAL))
        stdscr.erase()
        _status(stdscr, status, is_err)
        sh, sw = stdscr.getmaxyx()

        actual_bw = min(bw, sw - 2)
        win, by, bx = _new_centered(stdscr, bh, actual_bw)
        _box(win)

        pg = f' {"Add New Album" if is_add else "Edit Album"} '
        _put(win, 0, (actual_bw - len(pg)) // 2, pg,
             curses.color_pair(C_TITLE) | curses.A_BOLD)

        lx = 3
        fx = 12
        fw = actual_bw - fx - 4

        cur_pos = None
        for i, (lbl, fld) in enumerate(zip(text_labels, text_fields)):
            row = 2 + i * 3
            _put(win, row, lx, lbl, curses.color_pair(C_NORMAL))
            cx = fld.draw(win, row, fx, fw, focus == i)
            if focus == i:
                cur_pos = (by + row, bx + _clamp(cx, fx, fx + fw - 1))

        g_row = 2 + n_tf * 3
        _put(win, g_row, lx, 'Genres:', curses.color_pair(C_NORMAL))
        g_disp = ', '.join(sorted(sel_genres)) if sel_genres else '(none selected)'
        g_attr = curses.color_pair(C_BTN_F) | curses.A_BOLD \
                 if focus == n_tf else curses.color_pair(C_FIELD)
        _put(win, g_row, fx, f'[{g_disp[:fw - 2]:<{fw - 2}}]', g_attr, fw)

        btn_row = bh - 3
        for bi, lbl in enumerate(['[ Save ]', '[ Cancel ]']):
            bxp = actual_bw // 4 + bi * (actual_bw // 3)
            attr = curses.color_pair(C_BTN_F) | curses.A_BOLD \
                   if focus == n_tf + 1 + bi else curses.color_pair(C_BTN)
            _put(win, btn_row, bxp, lbl, attr)

        hint = 'Tab/↑↓=navigate  Enter=select  Esc=cancel'
        _put(win, bh - 1, max(1, (actual_bw - len(hint)) // 2), hint,
             curses.color_pair(C_BORDER))

        stdscr.noutrefresh()
        win.noutrefresh()

        if cur_pos:
            curses.curs_set(1)
            try:
                curses.setsyx(*cur_pos)
            except curses.error:
                pass
        else:
            curses.curs_set(0)

        curses.doupdate()

        ch = stdscr.getch()
        del win

        n_focus = n_tf + 3

        if ch in (9, curses.KEY_DOWN):
            focus = (focus + 1) % n_focus
        elif ch == curses.KEY_UP:
            focus = (focus - 1) % n_focus
        elif ch == 27:
            return False
        elif ch in (10, 13):
            if focus == n_tf:  # genres button
                sel_genres = genre_picker(stdscr, genres, sel_genres)
            elif focus == n_tf + 1:  # save
                result = _do_save(stdscr, is_add, album_id,
                                  f_title.value.strip(),
                                  f_year.value.strip(),
                                  f_artist.value.strip() if is_add else None,
                                  sel_genres)
                if result is True:
                    curses.curs_set(1)
                    return True
                elif result is not None:
                    status = result
                    is_err = True
            elif focus == n_tf + 2:  # cancel
                return False
            else:
                focus = (focus + 1) % n_focus
        else:
            if focus < n_tf:
                text_fields[focus].handle(ch)


def _do_save(stdscr, is_add, album_id, title, year, artist_name, sel_genres):
    """
    Save the album to the database, return True on success, an error
    message on failure, or None if cancelled
    """
    if not title:
        return 'Title is required.'

    if is_add:
        if not artist_name:
            return 'Artist is required.'

        matching, error = db.search_artists(artist_name)
        if error:
            return f'Error looking up artist: {error}'

        artist_id = None
        match_exact = False
        match_othercase = False
        similar_artist = None

        for a in matching:
            if a[1] == artist_name:
                match_exact = True
                artist_id = a[0]
                break
            if a[1].lower() == artist_name.lower():
                match_othercase = True
                artist_id = a[0]
                similar_artist = a[1]

        add_artist = False
        if not match_exact and not match_othercase:
            if not confirm(stdscr, 'Add New Artist?',
                           f'Artist "{artist_name}" not found.\nAdd as new artist?'):
                alert(stdscr, 'Cancelled', 'Save cancelled.')
                return None
            add_artist = True
        elif match_othercase:
            if confirm(stdscr, 'Did you mean…',
                       f'Did you mean "{similar_artist}"?'):
                artist_name = similar_artist
            else:
                if not confirm(stdscr, 'Add New Artist?',
                               f'Add "{artist_name}" as a new artist?'):
                    alert(stdscr, 'Cancelled', 'Save cancelled.')
                    return None
                add_artist = True

        if add_artist:
            error = db.add_album(title=title, year=year, genres=sel_genres,
                                 add_artist=True, artist_name=artist_name)
        else:
            error = db.add_album(title=title, year=year, genres=sel_genres,
                                 add_artist=False, artist_id=artist_id)
    else:
        error = db.update_album(album_id, title, year, sel_genres)

    return f'Error saving: {error}' if error else True


##########
# delete #
##########

def delete_album(stdscr, album_data):
    """Confirm and delete the album, return True if deleted"""
    msg = (f'Delete "{album_data["title"]}"\n'
           f'by {album_data["artist"]}?\n\nThis cannot be undone.')
    if not confirm(stdscr, 'Confirm Delete', msg):
        return False
    error = db.delete_album(album_data['album_id'])
    if error:
        alert(stdscr, 'Delete Failed', error, error=True)
        return False
    return True


###############
# entry point #
###############

def main(stdscr):
    _init_colors()
    stdscr.keypad(True)
    curses.curs_set(1)

    if not login_screen(stdscr):
        return

    genres, error = db.retrieve_genres()
    if error:
        alert(stdscr, 'Warning',
              f'Could not retrieve genre list:\n{error}', error=True)
        genres = []

    while True:
        action, data = search_screen(stdscr, genres)

        if action == 'quit':
            break
        elif action == 'add':
            edit_screen(stdscr, is_add=True, album_data=None, genres=genres)
        elif action == 'edit':
            edit_screen(stdscr, is_add=False, album_data=data, genres=genres)
        elif action == 'delete':
            delete_album(stdscr, data)


if __name__ == '__main__':
    curses.wrapper(main)
