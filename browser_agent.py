# ============================================================
#  R.S. - Red Shirt AI Assistant
#  browser_agent.py — Autonomous browser control
#  RS opens websites, clicks, fills forms, reads pages
#  like a real human browsing the web
# ============================================================

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
import time
import random
import os
import json

# ── Settings ─────────────────────────────────────────────────
BROWSER_DATA_DIR  = "browser_data"   # Saves login sessions
DOWNLOAD_DIR      = "downloads"
os.makedirs(BROWSER_DATA_DIR, exist_ok=True)
os.makedirs(DOWNLOAD_DIR,     exist_ok=True)

# ── Global browser instance ───────────────────────────────────
_playwright = None
_browser    = None
_context    = None
_page       = None


# ============================================================
#  PART 1 — START & STOP BROWSER
# ============================================================

def start_browser(headless=False, save_session=True):
    """
    Starts the browser.
    headless=False  → you can see the browser window
    headless=True   → browser runs hidden in background
    save_session    → remembers logins between sessions
    """
    global _playwright, _browser, _context, _page

    try:
        print("🌐 Starting browser...")
        _playwright = sync_playwright().start()

        if save_session:
            # Use persistent context — saves cookies, logins, history
            _context = _playwright.chromium.launch_persistent_context(
                user_data_dir    = BROWSER_DATA_DIR,
                headless         = headless,
                args             = ['--start-maximized'],
                no_viewport      = True,
                accept_downloads = True,
                downloads_path   = DOWNLOAD_DIR
            )
            _page = _context.pages[0] if _context.pages else _context.new_page()
        else:
            # Fresh browser every time
            _browser = _playwright.chromium.launch(
                headless = headless,
                args     = ['--start-maximized']
            )
            _context = _browser.new_context(
                no_viewport      = True,
                accept_downloads = True,
                downloads_path   = DOWNLOAD_DIR
            )
            _page = _context.new_page()

        print("✅ Browser started!")
        return _page

    except Exception as e:
        print(f"❌ Browser start error: {e}")
        return None


def stop_browser():
    """Closes the browser"""
    global _playwright, _browser, _context, _page
    try:
        if _context:  _context.close()
        if _browser:  _browser.close()
        if _playwright: _playwright.stop()
        _page = _context = _browser = _playwright = None
        print("✅ Browser closed")
    except Exception as e:
        print(f"❌ Browser close error: {e}")


def get_page():
    """Returns current page or starts browser if not running"""
    global _page
    if not _page:
        start_browser()
    return _page


# ============================================================
#  PART 2 — NAVIGATION
# ============================================================

def go_to(url):
    """
    Opens a URL in the browser.
    Automatically adds https:// if missing.
    """
    try:
        page = get_page()

        # Add https if missing
        if not url.startswith('http'):
            url = 'https://' + url

        print(f"🌐 Going to: {url}")
        page.goto(url, wait_until='domcontentloaded', timeout=30000)
        time.sleep(random.uniform(0.5, 1.5))
        print(f"✅ Loaded: {page.title()}")
        return True

    except PlaywrightTimeout:
        print(f"⚠️  Page load timeout — continuing anyway")
        return True
    except Exception as e:
        print(f"❌ Navigation error: {e}")
        return False


def go_back():
    """Goes back to previous page"""
    get_page().go_back()
    time.sleep(1)


def go_forward():
    """Goes forward to next page"""
    get_page().go_forward()
    time.sleep(1)


def refresh():
    """Refreshes current page"""
    get_page().reload()
    time.sleep(1)


def get_current_url():
    """Returns current page URL"""
    return get_page().url


def get_page_title():
    """Returns current page title"""
    return get_page().title()


# ============================================================
#  PART 3 — CLICKING & TYPING
# ============================================================

def click_element(selector=None, text=None, x=None, y=None):
    """
    Clicks an element on the page.
    You can find it by:
      selector → CSS selector like '#search-btn' or 'button.submit'
      text     → visible text like 'Sign In' or 'Submit'
      x, y     → screen coordinates
    """
    try:
        page = get_page()

        if text:
            # Find by visible text
            element = page.get_by_text(text, exact=False).first
            element.click()
            print(f"✅ Clicked text: '{text}'")

        elif selector:
            # Find by CSS selector
            page.click(selector, timeout=5000)
            print(f"✅ Clicked selector: '{selector}'")

        elif x and y:
            # Click by coordinates
            page.mouse.click(x, y)
            print(f"✅ Clicked at ({x}, {y})")

        time.sleep(random.uniform(0.3, 0.8))
        return True

    except Exception as e:
        print(f"❌ Click error: {e}")
        return False


def type_in(selector=None, text=None, clear_first=True, human_speed=True):
    """
    Types text into an input field.
    selector    → CSS selector of the input box
    text        → what to type
    clear_first → clears existing text before typing
    human_speed → types with random delay (more human)
    """
    try:
        page = get_page()

        if selector:
            element = page.locator(selector).first

            if clear_first:
                element.clear()
                time.sleep(0.1)

            if human_speed:
                # Type character by character with random delay
                for char in text:
                    element.type(char, delay=random.randint(30, 100))
            else:
                element.fill(text)

        print(f"⌨️  Typed into {selector}: {text[:30]}...")
        time.sleep(0.3)
        return True

    except Exception as e:
        print(f"❌ Type error: {e}")
        return False


def press_key(key):
    """Presses a keyboard key in browser"""
    try:
        get_page().keyboard.press(key)
        time.sleep(0.2)
        return True
    except Exception as e:
        print(f"❌ Key press error: {e}")
        return False


def scroll_page(direction='down', amount=500):
    """
    Scrolls the page.
    amount = pixels to scroll
    """
    try:
        page = get_page()
        if direction == 'down':
            page.mouse.wheel(0, amount)
        else:
            page.mouse.wheel(0, -amount)
        time.sleep(0.3)
        return True
    except Exception as e:
        print(f"❌ Scroll error: {e}")
        return False


# ============================================================
#  PART 4 — READING PAGE CONTENT
# ============================================================

def get_page_text():
    """Gets all visible text from current page"""
    try:
        text = get_page().inner_text('body')
        return text
    except Exception as e:
        print(f"❌ Get text error: {e}")
        return ""


def get_element_text(selector):
    """Gets text of a specific element"""
    try:
        return get_page().inner_text(selector)
    except:
        return ""


def find_text_on_page(search_text):
    """Checks if text exists on current page"""
    page_text = get_page_text().lower()
    return search_text.lower() in page_text


def get_all_links():
    """Gets all links on current page"""
    try:
        links = get_page().eval_on_selector_all(
            'a[href]',
            'elements => elements.map(e => ({text: e.innerText, href: e.href}))'
        )
        return links
    except:
        return []


def take_browser_screenshot(filename=None):
    """Takes screenshot of browser page"""
    try:
        if not filename:
            import datetime
            filename = f"screenshots/browser_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        os.makedirs("screenshots", exist_ok=True)
        get_page().screenshot(path=filename, full_page=False)
        print(f"📸 Browser screenshot: {filename}")
        return filename
    except Exception as e:
        print(f"❌ Screenshot error: {e}")
        return None


# ============================================================
#  PART 5 — GOOGLE SEARCH
# ============================================================

def google_search(query):
    """
    Searches Google and returns results.
    """
    try:
        print(f"🔍 Googling: {query}")
        go_to(f"https://www.google.com/search?q={query.replace(' ', '+')}")
        time.sleep(2)

        # Extract search results
        results = get_page().eval_on_selector_all(
            'div.g',
            '''elements => elements.slice(0,5).map(e => ({
                title: e.querySelector('h3')?.innerText || "",
                url:   e.querySelector('a')?.href || "",
                desc:  e.querySelector('.VwiC3b')?.innerText || ""
            }))'''
        )

        print(f"✅ Found {len(results)} results")
        return results

    except Exception as e:
        print(f"❌ Google search error: {e}")
        return []


def youtube_search(query):
    """Searches YouTube and returns video results"""
    try:
        print(f"▶️  YouTube search: {query}")
        go_to(f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}")
        time.sleep(3)

        results = get_page().eval_on_selector_all(
            'ytd-video-renderer',
            '''elements => elements.slice(0,5).map(e => ({
                title: e.querySelector('#video-title')?.innerText || "",
                url:   e.querySelector('#video-title')?.href || "",
                channel: e.querySelector('#channel-name')?.innerText || ""
            }))'''
        )

        print(f"✅ Found {len(results)} videos")
        return results

    except Exception as e:
        print(f"❌ YouTube search error: {e}")
        return []


def play_youtube(query):
    """Searches YouTube and plays the first result"""
    try:
        results = youtube_search(query)
        if results and results[0].get('url'):
            go_to(results[0]['url'])
            time.sleep(3)

            # Click play button if paused
            try:
                get_page().click('button.ytp-play-button', timeout=3000)
            except:
                pass

            print(f"▶️  Playing: {results[0].get('title', query)}")
            return True
        return False
    except Exception as e:
        print(f"❌ YouTube play error: {e}")
        return False


# ============================================================
#  PART 6 — WHATSAPP WEB
# ============================================================

def open_whatsapp():
    """Opens WhatsApp Web"""
    print("💬 Opening WhatsApp Web...")
    go_to("https://web.whatsapp.com")
    time.sleep(5)
    print("✅ WhatsApp Web opened")
    print("   Scan QR code if first time!")


def send_whatsapp_message(contact_name, message):
    """
    Sends a WhatsApp message to a contact.
    contact_name: name as it appears in WhatsApp
    message: text to send
    """
    try:
        print(f"💬 Sending WhatsApp to {contact_name}...")

        # Make sure WhatsApp is open
        if 'web.whatsapp.com' not in get_current_url():
            open_whatsapp()
            time.sleep(5)

        # Search for contact
        search_box = get_page().locator('[data-testid="chat-list-search"]')
        search_box.click()
        time.sleep(0.5)
        search_box.fill('')
        time.sleep(0.3)

        for char in contact_name:
            search_box.type(char, delay=random.randint(50, 150))

        time.sleep(2)

        # Click first result
        first_result = get_page().locator('[data-testid="cell-frame-container"]').first
        first_result.click()
        time.sleep(1)

        # Type and send message
        msg_box = get_page().locator('[data-testid="conversation-compose-box-input"]')
        msg_box.click()
        time.sleep(0.3)

        for char in message:
            msg_box.type(char, delay=random.randint(30, 80))

        time.sleep(0.5)

        # Send
        get_page().keyboard.press('Enter')
        time.sleep(1)

        print(f"✅ WhatsApp message sent to {contact_name}!")
        return True

    except Exception as e:
        print(f"❌ WhatsApp error: {e}")
        return False


def read_whatsapp_messages(contact_name):
    """Reads latest messages from a WhatsApp contact"""
    try:
        # Search and open contact
        search_box = get_page().locator('[data-testid="chat-list-search"]')
        search_box.click()
        search_box.fill(contact_name)
        time.sleep(2)

        get_page().locator('[data-testid="cell-frame-container"]').first.click()
        time.sleep(1)

        # Get messages
        messages = get_page().eval_on_selector_all(
            '[data-testid="msg-container"]',
            '''elements => elements.slice(-10).map(e => ({
                text: e.querySelector('.copyable-text')?.innerText || "",
                time: e.querySelector('[data-testid="msg-meta"]')?.innerText || ""
            }))'''
        )

        return messages

    except Exception as e:
        print(f"❌ Read WhatsApp error: {e}")
        return []


# ============================================================
#  PART 7 — GMAIL
# ============================================================

def open_gmail():
    """Opens Gmail"""
    print("📧 Opening Gmail...")
    go_to("https://mail.google.com")
    time.sleep(4)
    print("✅ Gmail opened")


def read_emails(count=5):
    """Reads latest emails from Gmail inbox"""
    try:
        if 'mail.google.com' not in get_current_url():
            open_gmail()
            time.sleep(4)

        emails = get_page().eval_on_selector_all(
            'tr.zA',
            f'''elements => elements.slice(0,{count}).map(e => ({{
                sender:  e.querySelector('.yX')?.innerText || "",
                subject: e.querySelector('.y6')?.innerText || "",
                preview: e.querySelector('.y2')?.innerText || "",
                time:    e.querySelector('.xW')?.innerText || ""
            }}))'''
        )

        print(f"✅ Found {len(emails)} emails")
        return emails

    except Exception as e:
        print(f"❌ Read email error: {e}")
        return []


def send_gmail(to, subject, body):
    """
    Sends an email via Gmail web interface.
    """
    try:
        print(f"📧 Sending email to {to}...")

        if 'mail.google.com' not in get_current_url():
            open_gmail()
            time.sleep(4)

        # Click Compose button
        get_page().click('[data-tooltip="Compose"]', timeout=5000)
        time.sleep(1.5)

        # Fill To field
        to_field = get_page().locator('[name="to"]')
        to_field.click()
        to_field.fill(to)
        get_page().keyboard.press('Tab')
        time.sleep(0.5)

        # Fill Subject
        subj_field = get_page().locator('[name="subjectbox"]')
        subj_field.click()
        subj_field.fill(subject)
        time.sleep(0.3)

        # Fill Body
        body_field = get_page().locator('[role="textbox"][g_editable="true"]')
        body_field.click()
        for char in body:
            body_field.type(char, delay=random.randint(20, 60))
        time.sleep(0.5)

        # Send
        get_page().click('[data-tooltip="Send"]')
        time.sleep(2)

        print(f"✅ Email sent to {to}!")
        return True

    except Exception as e:
        print(f"❌ Send email error: {e}")
        return False


# ============================================================
#  PART 8 — FILE DOWNLOADS
# ============================================================

def download_file(url, filename=None):
    """Downloads a file from URL"""
    try:
        print(f"⬇️  Downloading: {url}")
        page = get_page()

        with page.expect_download() as dl_info:
            page.goto(url)

        download = dl_info.value
        save_path = os.path.join(DOWNLOAD_DIR, filename or download.suggested_filename)
        download.save_as(save_path)

        print(f"✅ Downloaded to: {save_path}")
        return save_path

    except Exception as e:
        print(f"❌ Download error: {e}")
        return None


# ============================================================
#  MAIN — Test when run directly
# ============================================================

if __name__ == "__main__":
    print("=" * 50)
    print("  RS Browser Agent — Test Mode")
    print("=" * 50)
    print()
    print("  1 → Open Google and search")
    print("  2 → Play YouTube video")
    print("  3 → Open WhatsApp Web")
    print("  4 → Open Gmail")
    print()

    choice = input("Enter choice: ").strip()

    if choice == "1":
        start_browser(headless=False)
        query   = input("Search query: ")
        results = google_search(query)
        for r in results:
            print(f"  • {r.get('title','')}")
            print(f"    {r.get('url','')}")
        input("Press Enter to close browser...")
        stop_browser()

    elif choice == "2":
        start_browser(headless=False)
        query = input("What to play on YouTube: ")
        play_youtube(query)
        input("Press Enter to close browser...")
        stop_browser()

    elif choice == "3":
        start_browser(headless=False, save_session=True)
        open_whatsapp()
        input("Press Enter to close browser...")
        stop_browser()

    elif choice == "4":
        start_browser(headless=False, save_session=True)
        open_gmail()
        emails = read_emails()
        for e in emails:
            print(f"  From: {e.get('sender','')}")
            print(f"  Subj: {e.get('subject','')}")
            print()
        input("Press Enter to close browser...")
        stop_browser()