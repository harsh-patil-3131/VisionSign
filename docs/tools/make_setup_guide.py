"""Generate docs/VisionSign_Setup_Guide.pdf.

    pip install reportlab
    python docs/tools/make_setup_guide.py docs/VisionSign_Setup_Guide.pdf
"""
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    XPreformatted,
)

OUT = sys.argv[1]
BRAND = colors.HexColor("#1899d6")
INK = colors.HexColor("#3c3c3c")
MUTED = colors.HexColor("#6b6b6b")
CODE_BG = colors.HexColor("#f1f3f7")
NOTE_BG = colors.HexColor("#eaf7fe")
WARN_BG = colors.HexColor("#fff5cc")

ss = getSampleStyleSheet()
title = ParagraphStyle("t", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=24, textColor=BRAND, spaceAfter=4)
subtitle = ParagraphStyle("st", parent=ss["Normal"], fontSize=11, textColor=MUTED, alignment=TA_CENTER, spaceAfter=14)
h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontName="Helvetica-Bold", fontSize=16, textColor=BRAND, spaceBefore=12, spaceAfter=6, keepWithNext=1)
h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=12.5, textColor=INK, spaceBefore=10, spaceAfter=4, keepWithNext=1)
body = ParagraphStyle("b", parent=ss["Normal"], fontName="Helvetica", fontSize=10, leading=14, textColor=INK, spaceAfter=4)
small = ParagraphStyle("s", parent=body, fontSize=8.5, leading=11, textColor=MUTED)
bullet = ParagraphStyle("bl", parent=body, leftIndent=14, bulletIndent=4, spaceAfter=2)
code = ParagraphStyle("c", fontName="Courier", fontSize=9, leading=12, textColor=colors.black)
cell = ParagraphStyle("cell", parent=body, fontSize=9, leading=12, spaceAfter=0)
cellb = ParagraphStyle("cellb", parent=cell, fontName="Helvetica-Bold")

story = []


def P(text, style=body):
    story.append(Paragraph(text, style))


def bullets(items):
    for it in items:
        story.append(Paragraph(it, bullet, bulletText="\u2022"))


def numbered(items):
    for i, it in enumerate(items, 1):
        story.append(Paragraph(it, bullet, bulletText=f"{i}."))


def box(flowables, bg, border):
    t = Table([[flowables]], colWidths=[170 * mm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("BOX", (0, 0), (-1, -1), 0.6, border),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return t


def CODE(text):
    story.append(Spacer(1, 2))
    story.append(box(XPreformatted(text, code), CODE_BG, colors.HexColor("#d6dbe4")))
    story.append(Spacer(1, 6))


def NOTE(text, warn=False):
    story.append(box(Paragraph(text, cell), WARN_BG if warn else NOTE_BG, colors.HexColor("#e5a800") if warn else BRAND))
    story.append(Spacer(1, 6))


def STEP(n, heading):
    story.append(Paragraph(f"Step {n}: {heading}", h1))


def table(rows, widths):
    data = [[Paragraph(c, cellb if r == 0 else cell) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NOTE_BG),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cfd5df")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(KeepTogether([t]) if len(rows) <= 4 else t)
    story.append(Spacer(1, 8))


# ------------------------------------------------------------------ cover / overview
P("VisionSign 2.0", title)
P("Step-by-step guide: running the project on another Windows laptop", subtitle)

P("What you will end up with", h2)
bullets(
    [
        "The <b>backend</b> (FastAPI + SQLite database) running at <b>http://localhost:8000</b>",
        "The <b>frontend</b> (React website) running at <b>http://localhost:5173</b>",
        "Demo accounts (4 learners with progress + 1 admin), 123 vocabulary entries, 15 animations and the A-Z alphabet",
        "Optional: real sign recognition with <b>Ollama</b> (llava + llama3.2)",
    ]
)
P("Time needed", h2)
P("About 20-30 minutes the first time (mostly downloads). After that, starting the project takes 1 minute.")
P("What the new laptop needs", h2)
bullets(
    [
        "Windows 10 or 11, a working <b>internet connection</b> during setup (to download Python/Node packages)",
        "About 1.5 GB of free disk space (another ~7 GB if you install Ollama models)",
        "A webcam (built-in is fine) and Google Chrome or Microsoft Edge",
    ]
)
P("How the commands are shown", h2)
P(
    "Every command goes into <b>Windows PowerShell</b>. Grey boxes contain commands: type (or copy) the "
    "<b>whole line</b> and press <b>Enter</b>. Wait until the command finishes before typing the next one."
)
CODE("python --version")
NOTE(
    "<b>Tip - opening PowerShell inside a folder:</b> open the folder in File Explorer, click the address bar at the top, "
    "type <b>powershell</b> and press Enter. PowerShell opens already inside that folder, so you can skip the <b>cd</b> commands."
)

# ------------------------------------------------------------------ step 1
STEP(1, "Copy the project to the new laptop")
P("On the <b>current</b> laptop, a clean copy of the project has already been prepared:")
CODE("C:\\Users\\Sarang Kulkarni\\OneDrive\\Documents\\ASL\\visionsign_transfer.zip")
P(
    "It contains only the source code (about 250 KB). The large, machine-specific folders "
    "(<b>.venv</b>, <b>node_modules</b>) and the database are intentionally left out - they are recreated in the next steps."
)
numbered(
    [
        "Copy <b>visionsign_transfer.zip</b> to the new laptop (USB drive, Google Drive, email, etc.).",
        "On the new laptop create the folder <b>C:\\Projects</b>.",
        "Right-click the zip, choose <b>Extract All...</b>, and extract it into <b>C:\\Projects</b>.",
        "Check that the folder <b>C:\\Projects\\visionsign</b> now exists and contains <b>backend</b>, <b>frontend</b>, <b>ml</b> and <b>README.md</b>.",
    ]
)
NOTE(
    "Use a short, plain folder like <b>C:\\Projects</b>, not OneDrive, the Desktop or a deeply nested folder. OneDrive "
    "tries to sync thousands of package files, and Windows has a 260-character path limit: in a deep folder, "
    "<b>pip install</b> fails with \"No such file or directory\" for long file names inside onnxruntime.",
    warn=True,
)
NOTE(
    "Do <b>not</b> copy the old <b>.venv</b> or <b>node_modules</b> folders from the first laptop. They contain file paths of "
    "that laptop and will not work on the new one.",
    warn=True,
)

# ------------------------------------------------------------------ step 2
STEP(2, "Install Python and Node.js (one time)")
P("2a. Python", h2)
numbered(
    [
        "Go to <b>python.org</b> -> Downloads -> download <b>Python 3.12</b> or <b>3.13</b> for Windows.",
        "Run the installer. On the first screen <b>tick \"Add python.exe to PATH\"</b> (very important), then click <b>Install Now</b>.",
    ]
)
P("2b. Node.js", h2)
numbered(
    [
        "Go to <b>nodejs.org</b> and download the <b>LTS</b> version (22.x).",
        "Run the installer and keep all the default options.",
    ]
)
P("2c. Check the installation", h2)
P("<b>Close any open PowerShell windows</b>, open a new one, and run these two commands one at a time:")
CODE("python --version")
CODE("node --version")
P("You should see version numbers, e.g. <i>Python 3.12.x</i> and <i>v22.x.x</i>. If you see \"not recognized\", see Troubleshooting at the end.")

# ------------------------------------------------------------------ step 3
STEP(3, "Install the backend (one time)")
P("Open PowerShell and go to the backend folder:")
CODE('cd "C:\\Projects\\visionsign\\backend"')
P("Create a private Python environment for the project:")
CODE("python -m venv .venv")
P("Install the backend packages (takes 2-5 minutes; lots of text will scroll by):")
CODE(".\\.venv\\Scripts\\python -m pip install -r requirements-dev.txt")
P("It is finished when you get the prompt back without a red <b>ERROR</b> line.")

# ------------------------------------------------------------------ step 4
STEP(4, "Create the settings file (one time)")
P("Still in the <b>backend</b> folder, create the settings file from the template:")
CODE("copy .env.example .env")
P("Generate a random secret key for logins. The command prints one long line of random characters - <b>copy it</b>:")
CODE('.\\.venv\\Scripts\\python -c "import secrets; print(secrets.token_urlsafe(48))"')
P("Open the settings file in Notepad:")
CODE("notepad .env")
P("In Notepad, change these two lines, then <b>save (Ctrl+S)</b> and close Notepad:")
table(
    [
        ["Line in .env", "Change it to"],
        ["JWT_SECRET=change-me-to-a-long-random-string", "JWT_SECRET=<i>the random line you copied</i>"],
        ["VISION_PROVIDER=ollama", "VISION_PROVIDER=<b>mock</b>   (switch to ollama later, see Step 8)"],
    ],
    [80, 90],
)
NOTE(
    "<b>mock</b> mode lets the whole application run without any AI model installed. The website then clearly shows a "
    "\"Mock Mode\" banner, because the predictions are simulated. Step 8 explains how to enable real recognition."
)

# ------------------------------------------------------------------ step 5
STEP(5, "Create the database and demo data (one time)")
P("Still in the <b>backend</b> folder. First create all database tables:")
CODE(".\\.venv\\Scripts\\alembic upgrade head")
P("Then load the learning content (3 units, 15 lessons, 15 signs) and the demo accounts:")
CODE(".\\.venv\\Scripts\\python -m app.seed --demo")
P("You should see lines like <b>Seeded 3 units / 15 lesson signs</b>, <b>Vocabulary: 108 created, 15 updated</b>, "
  "<b>Schematic animations added: 15</b> and five <b>Demo ... created</b> lines (4 learners, 1 admin).")

# ------------------------------------------------------------------ step 6
STEP(6, "Start the backend")
P("Still in the <b>backend</b> folder:")
CODE(".\\.venv\\Scripts\\python -m uvicorn app.main:app --reload --port 8000")
P("When you see <b>Application startup complete</b>, the backend is running. <b>Keep this window open</b> - closing it stops the server.")
P("Check it in the browser:")
bullets(
    [
        "<b>http://localhost:8000/health</b> - should show <b>\"database\": {\"status\": \"ok\"}</b>",
        "<b>http://localhost:8000/docs</b> - the Swagger API documentation (useful in the viva)",
    ]
)
NOTE("If Windows Firewall asks whether Python may use the network, click <b>Allow</b> (private networks are enough).")

# ------------------------------------------------------------------ step 7
STEP(7, "Install and start the frontend")
P("Open a <b>second</b> PowerShell window (leave the backend window running) and go to the frontend folder:")
CODE('cd "C:\\Projects\\visionsign\\frontend"')
P("Install the website packages - <b>only the first time</b> (takes 1-3 minutes):")
CODE("npm install")
P("Start the website:")
CODE("npm run dev")
P("When you see <b>Local: http://localhost:5173/</b>, open <b>http://localhost:5173</b> in Chrome or Edge.")
P("Log in", h2)
P(
    "Log in with one of the demo accounts created in Step 5 (learner accounts and an <b>admin</b> account). The usernames "
    "and the shared demo password are listed in <b>README.md, section 7 \"Test credentials\"</b> "
    "(open C:\\Projects\\visionsign\\README.md with Notepad). You can also create a new account with <b>Sign up</b>."
)
P(
    "When a page asks for the camera, click <b>Allow</b>. The camera works on <b>http://localhost</b> without any extra settings."
)

# ------------------------------------------------------------------ step 8
STEP(8, "Optional: real sign recognition with Ollama")
P(
    "Without this step the app runs in Mock Mode (everything works; camera predictions are simulated and clearly labelled). "
    "To use the real Stage 3 recogniser described in the report "
    "(llava for signs, llama3.2 for sentences):"
)
numbered(
    [
        "Download and install Ollama from <b>ollama.com</b> (it starts automatically in the background).",
        "In PowerShell, download the two models (about 7 GB in total; may take a while):",
    ]
)
CODE("ollama pull llava")
CODE("ollama pull llama3.2")
numbered(
    [
        "Open <b>backend\\.env</b> in Notepad and change <b>VISION_PROVIDER=mock</b> to <b>VISION_PROVIDER=ollama</b>. Save.",
        "Restart the backend: in the backend window press <b>Ctrl+C</b>, then run the Step 6 command again.",
        "Open <b>http://localhost:8000/health</b>: <b>vision</b> and <b>text_model</b> should both show <b>\"ok\"</b>.",
    ]
)
NOTE(
    "Without a graphics card (GPU), Ollama needs about 3-10 seconds per camera frame. In the app, set the frame rate to "
    "<b>2 FPS</b> and hold each sign steady. The recogniser is a general vision model, not trained on ASL, so results vary - "
    "keep Mock Mode as a reliable fallback for the demonstration.",
    warn=True,
)

# ------------------------------------------------------------------ daily use
story.append(PageBreak())
P("Every time you want to run the project", h1)
P("After the one-time setup, you only need these two windows:")
table(
    [
        ["Window", "Folder", "Command"],
        ["PowerShell 1 (backend)", "C:\\Projects\\visionsign\\backend", ".\\.venv\\Scripts\\python -m uvicorn app.main:app --reload --port 8000"],
        ["PowerShell 2 (frontend)", "C:\\Projects\\visionsign\\frontend", "npm run dev"],
    ],
    [38, 55, 77],
)
P("Then open <b>http://localhost:5173</b>. To stop, press <b>Ctrl+C</b> in both windows.")

P("Useful extra commands (run in the backend folder)", h1)
P("Run the automated tests (148 tests should pass, about 1-2 minutes):", h2)
CODE(".\\.venv\\Scripts\\python -m pytest")
P("Show the real project statistics (vocabulary, media, recognition support):", h2)
CODE(".\.venv\Scripts\python -m scripts.project_stats")
P("Reset the database to a fresh demo state (stop the backend first):", h2)
CODE("del visionsign.db")
CODE("Remove-Item -Recurse -Force media")
CODE(".\\.venv\\Scripts\\alembic upgrade head")
CODE(".\\.venv\\Scripts\\python -m app.seed --demo")
P("Email verification / password reset links", h2)
P(
    "No email server is configured, so when you register or click \"Forgot password\", the link is printed in the "
    "<b>backend window</b> in a line starting with <b>EMAIL (SMTP not configured)</b>. Copy that link into the browser."
)

# ------------------------------------------------------------------ troubleshooting
P("Troubleshooting", h1)
table(
    [
        ["Problem", "Solution"],
        [
            "<b>python</b> or <b>npm</b> \"is not recognized\"",
            "Python: run the installer again, choose <b>Modify</b>/<b>Repair</b> and make sure \"Add to PATH\" is ticked. "
            "Node: restart PowerShell (or the laptop) after installing.",
        ],
        ["<b>pip install</b> or <b>npm install</b> fails / is very slow", "Check the internet connection; make sure the project is in C:\\Projects (not OneDrive); run the command again."],
        ["pip error \"No such file or directory\" with a very long path", "Windows path-length limit. Move the project to a short folder such as C:\\Projects, delete the .venv folder and repeat Step 3."],
        ["\"Administrators only\" page", "You are logged in as a learner. Log in as the admin demo account to open the admin dashboard."],
        ["Voice input button missing or not working", "Use Chrome or Edge, allow the microphone, and stay online (Chrome uses Google's speech service)."],
        ["Website shows \"Cannot reach the VisionSign server\"", "The backend is not running. Start it (Step 6) and reload the page."],
        ["\"A database error occurred\" or tables missing", "Run the Step 5 commands in the backend folder."],
        ["Port 8000 or 5173 already in use", "Another copy is still running. Close old PowerShell windows, or restart the laptop."],
        ["Camera does not start / permission denied", "Click the camera icon in the browser address bar -> Allow, then reload. Close Zoom/Teams/Camera app that may be using the webcam."],
        ["Page shows \"Mock Mode\"", "Normal when VISION_PROVIDER=mock. Follow Step 8 for real recognition."],
        ["Health page shows Ollama \"down\"", "Start the Ollama app, check the two models are pulled (<b>ollama list</b>), restart the backend."],
        ["Logged out unexpectedly", "A login session lasts up to 14 days (the app renews the 24-hour access token automatically). After that, or after changing the password, just log in again."],
    ],
    [60, 110],
)

P("Checklist before the demonstration / viva", h1)
bullets(
    [
        "Both windows running; <b>http://localhost:8000/health</b> shows the database \"ok\".",
        "Log in with a demo learner; Home shows streak, XP and league rank.",
        "Open a lesson and do a practice check with the webcam; open Sign to Text and show the sentence.",
        "Dictionary: search, open a category, filter by Animation, open Hello and play the animation.",
        "Text to Sign: type a sentence with an unknown name (fingerspelling), use a quick phrase and voice input.",
        "Communicate: show both sides in one conversation; then show History and Favourites.",
        "Log in as admin: Overview statistics, upload media for a sign, validate an import file, Users page.",
        "Show <b>http://localhost:8000/docs</b> (Swagger) and run the tests (148 should pass).",
        "Follow docs\VIVA_PREPARATION.md for the full demo order, explanations and viva answers.",
    ]
)
story.append(Spacer(1, 10))
P("For full technical details (API, architecture, modules), see <b>README.md</b> in the project folder.", small)


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(20 * mm, 10 * mm, "VisionSign 2.0 - setup guide for a new laptop")
    canvas.drawRightString(190 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


doc = SimpleDocTemplate(
    OUT,
    pagesize=A4,
    leftMargin=20 * mm,
    rightMargin=20 * mm,
    topMargin=16 * mm,
    bottomMargin=18 * mm,
    title="VisionSign 2.0 - Setup Guide",
    author="VisionSign project team",
)
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("written", OUT)
