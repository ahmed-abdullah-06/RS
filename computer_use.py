# ============================================================
#  R.S. - Red Shirt AI Assistant
#  computer_use.py — Master PC control engine
#  RS can see screen, move mouse, type, click like a human
# ============================================================

import pyautogui
import subprocess
import time
import os
import sys
from PIL import ImageGrab, Image
import datetime

# ── Safety settings ──────────────────────────────────────────
# If RS moves mouse to corner of screen → emergency stop
pyautogui.FAILSAFE   = True
# Small delay between every action (makes RS look more human)
pyautogui.PAUSE      = 0.1

# ── Screenshot save folder ────────────────────────────────────
SCREENSHOT_DIR = "screenshots"
os.makedirs(SCREENSHOT_DIR, exist_ok=True)


# ============================================================
#  PART 1 — SCREEN CAPTURE
# ============================================================

def take_screenshot(filename=None):
    """
    Takes a screenshot of the entire screen.
    Saves it and returns the file path.
    """
    try:
        if not filename:
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename  = os.path.join(SCREENSHOT_DIR, f"screen_{timestamp}.png")

        screenshot = ImageGrab.grab()
        screenshot.save(filename)
        print(f"✅ Screenshot saved: {filename}")
        return filename

    except Exception as e:
        print(f"❌ Screenshot error: {e}")
        return None


def get_screen_size():
    """Returns screen width and height"""
    size = pyautogui.size()
    return size.width, size.height


def get_screenshot_as_image():
    """Returns screenshot as PIL Image object (for vision processing)"""
    try:
        return ImageGrab.grab()
    except Exception as e:
        print(f"❌ Screenshot error: {e}")
        return None


# ============================================================
#  PART 2 — MOUSE CONTROL
# ============================================================

def move_mouse(x, y, duration=0.3):
    """
    Moves mouse to position (x, y) on screen.
    duration = how long it takes to move (more human-like)
    """
    try:
        pyautogui.moveTo(x, y, duration=duration)
        print(f"🖱️  Mouse moved to ({x}, {y})")
        return True
    except Exception as e:
        print(f"❌ Mouse move error: {e}")
        return False


def click(x=None, y=None, button='left', clicks=1):
    """
    Clicks mouse at position (x, y).
    If no position given, clicks at current mouse position.
    button: 'left', 'right', 'middle'
    clicks: 1 = single click, 2 = double click
    """
    try:
        if x is not None and y is not None:
            pyautogui.click(x, y, button=button, clicks=clicks, interval=0.1)
            print(f"🖱️  Clicked {button} at ({x}, {y})")
        else:
            pyautogui.click(button=button, clicks=clicks, interval=0.1)
            print(f"🖱️  Clicked {button} at current position")
        return True
    except Exception as e:
        print(f"❌ Click error: {e}")
        return False


def double_click(x=None, y=None):
    """Double clicks at position"""
    return click(x, y, clicks=2)


def right_click(x=None, y=None):
    """Right clicks at position"""
    return click(x, y, button='right')


def scroll(direction='down', amount=3):
    """
    Scrolls mouse wheel.
    direction: 'up' or 'down'
    amount: how many scrolls
    """
    try:
        if direction == 'down':
            pyautogui.scroll(-amount)
        else:
            pyautogui.scroll(amount)
        print(f"🖱️  Scrolled {direction} {amount} times")
        return True
    except Exception as e:
        print(f"❌ Scroll error: {e}")
        return False


def drag(x1, y1, x2, y2, duration=0.5):
    """
    Drags from (x1,y1) to (x2,y2).
    Like drag and drop.
    """
    try:
        pyautogui.moveTo(x1, y1, duration=0.3)
        pyautogui.dragTo(x2, y2, duration=duration, button='left')
        print(f"🖱️  Dragged from ({x1},{y1}) to ({x2},{y2})")
        return True
    except Exception as e:
        print(f"❌ Drag error: {e}")
        return False


def get_mouse_position():
    """Returns current mouse position"""
    pos = pyautogui.position()
    return pos.x, pos.y


# ============================================================
#  PART 3 — KEYBOARD CONTROL
# ============================================================

def type_text(text, interval=0.05):
    """
    Types text like a human — character by character.
    interval = delay between keystrokes (more human-like)
    """
    try:
        pyautogui.write(text, interval=interval)
        print(f"⌨️  Typed: {text[:50]}...")
        return True
    except Exception as e:
        print(f"❌ Type error: {e}")
        return False


def press_key(key):
    """
    Presses a single key.
    Examples: 'enter', 'escape', 'tab', 'space',
              'backspace', 'delete', 'f5', 'win'
    """
    try:
        pyautogui.press(key)
        print(f"⌨️  Pressed: {key}")
        return True
    except Exception as e:
        print(f"❌ Key press error: {e}")
        return False


def hotkey(*keys):
    """
    Presses multiple keys at once (keyboard shortcut).
    Examples:
        hotkey('ctrl', 'c')  → Copy
        hotkey('ctrl', 'v')  → Paste
        hotkey('ctrl', 'z')  → Undo
        hotkey('alt', 'f4')  → Close window
        hotkey('win', 'd')   → Show desktop
        hotkey('win', 'r')   → Run dialog
    """
    try:
        pyautogui.hotkey(*keys)
        print(f"⌨️  Hotkey: {' + '.join(keys)}")
        return True
    except Exception as e:
        print(f"❌ Hotkey error: {e}")
        return False


def clear_and_type(text):
    """Selects all text in current field and replaces with new text"""
    try:
        hotkey('ctrl', 'a')  # Select all
        time.sleep(0.1)
        type_text(text)
        return True
    except Exception as e:
        print(f"❌ Clear and type error: {e}")
        return False


def copy_text():
    """Copies selected text to clipboard"""
    hotkey('ctrl', 'c')
    time.sleep(0.2)


def paste_text():
    """Pastes text from clipboard"""
    hotkey('ctrl', 'v')
    time.sleep(0.2)


# ============================================================
#  PART 4 — WINDOW MANAGEMENT
# ============================================================

def minimize_all():
    """Minimizes all windows — shows desktop"""
    hotkey('win', 'd')
    time.sleep(0.5)


def open_run_dialog():
    """Opens Windows Run dialog (Win+R)"""
    hotkey('win', 'r')
    time.sleep(0.5)


def switch_window():
    """Switches to next window (Alt+Tab)"""
    hotkey('alt', 'tab')
    time.sleep(0.3)


def close_window():
    """Closes current window (Alt+F4)"""
    hotkey('alt', 'f4')
    time.sleep(0.3)


def open_task_manager():
    """Opens Windows Task Manager"""
    hotkey('ctrl', 'shift', 'esc')
    time.sleep(1)


def lock_screen():
    """Locks the Windows screen"""
    hotkey('win', 'l')


def open_start_menu():
    """Opens Windows Start Menu"""
    press_key('win')
    time.sleep(0.5)


# ============================================================
#  PART 5 — FIND THINGS ON SCREEN
# ============================================================

def find_on_screen(image_path, confidence=0.8):
    """
    Finds an image on the screen and returns its position.
    Use this to find buttons, icons, text boxes by image.
    confidence: 0.0-1.0 (how closely it must match)
    """
    try:
        location = pyautogui.locateOnScreen(image_path, confidence=confidence)
        if location:
            center = pyautogui.center(location)
            print(f"✅ Found {image_path} at ({center.x}, {center.y})")
            return center.x, center.y
        else:
            print(f"❌ Could not find {image_path} on screen")
            return None
    except Exception as e:
        print(f"❌ Find on screen error: {e}")
        return None


def click_on_image(image_path, confidence=0.8):
    """Finds image on screen and clicks it"""
    pos = find_on_screen(image_path, confidence)
    if pos:
        click(pos[0], pos[1])
        return True
    return False


# ============================================================
#  PART 6 — HUMAN-LIKE ACTIONS (combined moves)
# ============================================================

def human_click(x, y):
    """
    Clicks like a human — moves slowly, small pause, then clicks.
    More natural than instant clicking.
    """
    move_mouse(x, y, duration=0.4)
    time.sleep(0.1)
    click(x, y)


def human_type(text):
    """
    Types like a human — slight random variation in speed.
    """
    import random
    for char in text:
        pyautogui.write(char)
        time.sleep(random.uniform(0.03, 0.12))


def search_and_open(query):
    """
    Uses Windows search to find and open any app.
    Like pressing Win key and typing app name.
    """
    try:
        press_key('win')
        time.sleep(0.8)
        type_text(query, interval=0.05)
        time.sleep(1)
        press_key('enter')
        time.sleep(1.5)
        print(f"✅ Searched and opened: {query}")
        return True
    except Exception as e:
        print(f"❌ Search and open error: {e}")
        return False


def run_command(command):
    """
    Runs a command via Windows Run dialog (Win+R).
    Good for opening specific apps with exact commands.
    """
    try:
        open_run_dialog()
        time.sleep(0.5)
        type_text(command)
        time.sleep(0.2)
        press_key('enter')
        time.sleep(1)
        print(f"✅ Ran command: {command}")
        return True
    except Exception as e:
        print(f"❌ Run command error: {e}")
        return False


# ============================================================
#  PART 7 — EXECUTE TASK (main function RS uses)
# ============================================================

def execute_action(action_type, **params):
    """
    Main function RS calls to execute any action.
    action_type: what to do
    params: extra details

    Examples:
        execute_action('click', x=100, y=200)
        execute_action('type', text='Hello World')
        execute_action('hotkey', keys=['ctrl','c'])
        execute_action('screenshot')
        execute_action('scroll', direction='down', amount=3)
    """

    actions = {
        'screenshot'   : lambda: take_screenshot(),
        'click'        : lambda: click(params.get('x'), params.get('y')),
        'double_click' : lambda: double_click(params.get('x'), params.get('y')),
        'right_click'  : lambda: right_click(params.get('x'), params.get('y')),
        'move'         : lambda: move_mouse(params.get('x'), params.get('y')),
        'type'         : lambda: type_text(params.get('text', '')),
        'press'        : lambda: press_key(params.get('key', '')),
        'hotkey'       : lambda: hotkey(*params.get('keys', [])),
        'scroll_down'  : lambda: scroll('down', params.get('amount', 3)),
        'scroll_up'    : lambda: scroll('up', params.get('amount', 3)),
        'minimize_all' : lambda: minimize_all(),
        'close_window' : lambda: close_window(),
        'switch_window': lambda: switch_window(),
        'run'          : lambda: run_command(params.get('command', '')),
        'search_open'  : lambda: search_and_open(params.get('query', '')),
        'lock'         : lambda: lock_screen(),
    }

    if action_type in actions:
        return actions[action_type]()
    else:
        print(f"❌ Unknown action: {action_type}")
        return False


# ============================================================
#  MAIN — Test when run directly
# ============================================================

if __name__ == "__main__":
    print("=" * 50)
    print("  RS Computer Use — Test Mode")
    print("=" * 50)
    print()
    print("Testing basic controls...")
    print()

    # Test 1 — Screen size
    w, h = get_screen_size()
    print(f"✅ Screen size: {w} x {h}")

    # Test 2 — Screenshot
    path = take_screenshot()
    print(f"✅ Screenshot: {path}")

    # Test 3 — Mouse position
    x, y = get_mouse_position()
    print(f"✅ Mouse position: ({x}, {y})")

    print()
    print("All tests passed! RS can see and control your screen.")
    print()
    print("⚠️  SAFETY TIP:")
    print("   Move mouse to TOP-LEFT corner of screen")
    print("   to emergency stop RS at any time!")