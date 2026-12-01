
import os
import re
import sqlite3
import hashlib
import secrets
import requests
import streamlit as st

from dotenv import load_dotenv
from groq import Groq
from gtts import gTTS
from io import BytesIO
from streamlit.components.v1 import html as render_html

# ==================================================
# 1. PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="AI Programming Chatbot",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

load_dotenv()

DB_NAME = "chatbot.db"
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
PISTON_API_URL = os.getenv("PISTON_API_URL", "").rstrip("/")
# Piston API Configuration
PISTON_API_URL = "https://api.onlinecompiler.io/api/v2/piston"
PISTON_API_KEY = st.secrets["PISTON_API_KEY"]


# ==================================================
# 2. PROGRAMMING LANGUAGE CONFIGURATION
# ==================================================

# Format: language: (Piston aliases, file extension)

LANGUAGE_CONFIG = {
    "Python": (["python", "py"], "py"),
    "C": (["c"], "c"),
    "C++": (["c++", "cpp"], "cpp"),
    "Java": (["java"], "java"),
    "JavaScript": (["javascript", "js"], "js"),
    "TypeScript": (["typescript", "ts"], "ts"),
    "C#": (["csharp", "c#", "cs"], "cs"),
    "PHP": (["php"], "php"),
    "Ruby": (["ruby", "rb"], "rb"),
    "Go": (["go"], "go"),
    "R": (["r"], "r"),
    "Swift": (["swift"], "swift"),
    "Kotlin": (["kotlin", "kt"], "kt"),
    "Dart": (["dart"], "dart"),
    "Rust": (["rust", "rs"], "rs"),
    "SQL": (["sql"], "sql"),
    "HTML": (["html"], "html"),
    "CSS": (["css"], "css"),
    "MATLAB": (["matlab", "octave"], "m"),
    "Perl": (["perl"], "pl"),
    "Scala": (["scala"], "scala"),
    "Assembly": (["assembly", "nasm"], "asm"),
    "Bash": (["bash", "sh"], "sh"),
    "Objective-C": (["objective-c", "objc"], "m"),
    "Visual Basic": (["visualbasic", "vb"], "vb"),
    "Solidity": (["solidity"], "sol"),
    "Lua": (["lua"], "lua"),
    "Haskell": (["haskell", "hs"], "hs"),
    "Julia": (["julia", "jl"], "jl"),
    "Groovy": (["groovy"], "groovy")
}

LANGUAGES = list(LANGUAGE_CONFIG.keys())

# ==================================================
# 3. DATABASE SETUP
# ==================================================

def get_db():
    return sqlite3.connect(DB_NAME)


def initialize_database():

    with get_db() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


initialize_database()

# ==================================================
# 4. PASSWORD SECURITY
# ==================================================

def hash_password(password, salt):

    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        bytes.fromhex(salt),
        200000
    ).hex()


def register_user(username, password):

    username = username.strip()

    if len(username) < 3:
        return False, "Username must contain at least 3 characters."

    if len(password) < 8:
        return False, "Password must contain at least 8 characters."

    salt = secrets.token_hex(16)
    password_hash = hash_password(password, salt)

    try:

        with get_db() as conn:

            conn.execute("""
                INSERT INTO users (username, password_hash, salt)
                VALUES (?, ?, ?)
            """, (username, password_hash, salt))

        return True, "Account created successfully!"

    except sqlite3.IntegrityError:

        return False, "Username already exists."


def login_user(username, password):

    with get_db() as conn:

        user = conn.execute("""
            SELECT password_hash, salt
            FROM users
            WHERE username = ?
        """, (username.strip(),)).fetchone()

    if not user:
        return False

    saved_hash, salt = user
    entered_hash = hash_password(password, salt)

    return secrets.compare_digest(saved_hash, entered_hash)

# ==================================================
# 5. CHAT DATABASE
# ==================================================

def save_message(username, role, content):

    with get_db() as conn:

        conn.execute("""
            INSERT INTO messages (username, role, content)
            VALUES (?, ?, ?)
        """, (username, role, content))


def load_messages(username):

    with get_db() as conn:

        rows = conn.execute("""
            SELECT role, content
            FROM messages
            WHERE username = ?
            ORDER BY id DESC
            LIMIT 100
        """, (username,)).fetchall()

    return [
        {"role": role, "content": content}
        for role, content in reversed(rows)
    ]


def clear_messages(username):

    with get_db() as conn:

        conn.execute(
            "DELETE FROM messages WHERE username = ?",
            (username,)
        )

# ==================================================
# 6. LOGIN AND REGISTRATION
# ==================================================

if "username" not in st.session_state:
    st.session_state.username = None

if st.session_state.username is None:

    st.title("🤖 AI Programming Chatbot")

    st.write(
        "Your personal AI programming assistant. "
        "Learn, generate, debug and execute code."
    )

    login_tab, register_tab = st.tabs(
        ["Login", "Create Account"]
    )

    with login_tab:

        with st.form("login_form"):

            username_input = st.text_input("Username")

            password_input = st.text_input(
                "Password",
                type="password"
            )

            login_button = st.form_submit_button(
                "Login",
                use_container_width=True
            )

            if login_button:

                if login_user(username_input, password_input):

                    st.session_state.username = username_input.strip()

                    st.session_state.messages = load_messages(
                        username_input.strip()
                    )

                    st.rerun()

                else:

                    st.error("Invalid username or password.")

    with register_tab:

        with st.form("register_form"):

            new_username = st.text_input("Choose Username")

            new_password = st.text_input(
                "Choose Password",
                type="password"
            )

            confirm_password = st.text_input(
                "Confirm Password",
                type="password"
            )

            register_button = st.form_submit_button(
                "Register",
                use_container_width=True
            )

            if register_button:

                if new_password != confirm_password:

                    st.error("Passwords do not match.")

                else:

                    success, message = register_user(
                        new_username,
                        new_password
                    )

                    if success:

                        st.success(message)
                        st.info("Please log in now.")

                    else:

                        st.error(message)

    st.stop()

# ==================================================
# 7. GROQ CONNECTION
# ==================================================

if not GROQ_API_KEY:

    st.error("GROQ_API_KEY is missing from your .env file.")
    st.stop()

client = Groq(api_key=GROQ_API_KEY)

username = st.session_state.username

if "messages" not in st.session_state:
    st.session_state.messages = load_messages(username)

if "prompt_box" not in st.session_state:
    st.session_state.prompt_box = ""

# ==================================================
# 8. THEME AND SIDEBAR
# ==================================================

st.sidebar.title("⚙️ Settings")

theme = st.sidebar.radio(
    "Choose Appearance",
    ["Light", "Dark"]
)

if theme == "Dark":

    st.markdown("""
        <style>
        .stApp {
            background-color: #101827;
            color: white;
        }
        [data-testid="stSidebar"] {
            background-color: #172235;
        }
        </style>
    """, unsafe_allow_html=True)

else:

    st.markdown("""
        <style>
        .stApp {
            background-color: #ffffff;
            color: #202020;
        }
        </style>
    """, unsafe_allow_html=True)

st.sidebar.success(f"Logged in as {username}")

if st.sidebar.button("Logout", use_container_width=True):

    st.session_state.username = None
    st.session_state.messages = []
    st.session_state.pop("prompt_box", None)

    st.rerun()

# ==================================================
# 9. LANGUAGE AND TASK SELECTION
# ==================================================

language = st.sidebar.selectbox(
    "Select Programming Language",
    LANGUAGES
)

task = st.sidebar.selectbox(
    "Select Task",
    [
        "General Chat",
        "Generate Code",
        "Explain Code",
        "Debug Code",
        "Learn Programming Concepts",
        "Practice Questions",
        "Optimize Code"
    ]
)

level = st.sidebar.selectbox(
    "Learning Level",
    ["Beginner", "Intermediate", "Advanced"]
)

voice_response = st.sidebar.checkbox(
    "Enable Voice Response",
    value=False
)

# ==================================================
# 10. CHAT MANAGEMENT
# ==================================================

st.sidebar.divider()
st.sidebar.subheader("💬 Chat Management")

st.sidebar.write(
    f"Saved messages: {len(st.session_state.messages)}"
)

if st.sidebar.button("🗑️ Clear Chat", use_container_width=True):

    clear_messages(username)
    st.session_state.messages = []

    st.rerun()

if st.session_state.messages:

    chat_text = "\n\n".join(
        f"{m['role'].upper()}:\n{m['content']}"
        for m in st.session_state.messages
    )

    st.sidebar.download_button(
        "⬇️ Download Chat",
        data=chat_text,
        file_name="chat_history.txt",
        mime="text/plain",
        use_container_width=True
    )

# ==================================================
# 11. MAIN INTERFACE
# ==================================================

st.title("🤖 AI-Assisted Programming Language Chatbot")

st.write(
    "Generate code, understand programming, "
    "debug errors and execute programs using AI."
)

st.info(
    f"Language: {language} | Task: {task} | Level: {level}"
)

# ==================================================
# 12. FILE UPLOAD
# ==================================================

st.subheader("📁 Upload Programming File")

uploaded_file = st.file_uploader(
    "Upload your programming file",
    type=[
        "py", "c", "cpp", "java", "js", "ts",
        "txt", "html", "css", "sql", "php",
        "rb", "go", "rs", "json", "kt",
        "swift", "r", "sh", "pl", "scala",
        "m", "vb", "sol", "lua", "hs",
        "jl", "groovy", "asm"
    ]
)

uploaded_context = ""

if uploaded_file:

    uploaded_context = uploaded_file.getvalue().decode(
        "utf-8",
        errors="replace"
    )

    st.success(f"Uploaded: {uploaded_file.name}")

    with st.expander("View uploaded file"):

        st.code(uploaded_context)

# ==================================================
# 13. VOICE INPUT
# ==================================================

st.subheader("🎤 Voice Input")

audio_file = st.audio_input(
    "Record your programming question",
    key="voice_recorder"
)

if audio_file is not None:

    audio_hash = hashlib.sha256(
        audio_file.getvalue()
    ).hexdigest()

    if st.session_state.get("last_audio_hash") != audio_hash:

        try:

            transcription = client.audio.transcriptions.create(
                file=(
                    "voice.wav",
                    audio_file.getvalue(),
                    "audio/wav"
                ),
                model="whisper-large-v3-turbo"
            )

            st.session_state.prompt_box = transcription.text
            st.session_state.last_audio_hash = audio_hash

            st.success("Voice converted into text!")

        except Exception as error:

            st.error(f"Voice transcription failed: {error}")

# ==================================================
# 14. DISPLAY CHAT HISTORY
# ==================================================

for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        st.markdown(message["content"])

        if message["role"] == "assistant":

            st.download_button(
                "Download response",
                data=message["content"],
                file_name="ai_response.md",
                mime="text/markdown",
                key=f"download_{hashlib.sha256(message['content'].encode()).hexdigest()}"
            )

# ==================================================
# 15. AI SYSTEM PROMPT
# ==================================================

task_instructions = {
    "General Chat":
        "Answer programming questions clearly and accurately.",

    "Generate Code":
        "Generate complete, working code in the selected language. Include comments and an example output.",

    "Explain Code":
        "Explain the supplied code line by line using simple language.",

    "Debug Code":
        "Find errors, explain why they occur, and provide corrected code.",

    "Learn Programming Concepts":
        "Teach programming concepts with simple explanations and examples.",

    "Practice Questions":
        "Create practice questions with answers and explanations.",

    "Optimize Code":
        "Improve code readability, performance and efficiency. Explain the changes."
}

system_prompt = f"""
You are an expert AI programming tutor.

Selected programming language: {language}
Selected task: {task}
Student level: {level}

Task instructions:
{task_instructions[task]}

Your responsibilities:

1. Generate correct code.
2. Explain code line by line.
3. Debug programming errors.
4. Correct code and explain corrections.
5. Optimize code.
6. Explain concepts using simple English.
7. Provide examples and expected outputs.
8. Create practice questions and answers.
9. Help students understand programming logic.
10. Prefer the selected programming language.

Adapt your explanation to the student's level.

For code requests:
- Use correct syntax.
- Include complete programs where appropriate.
- Use readable code blocks.
- Explain important steps.
- Mention expected output.
- Never claim code was executed unless it actually was.

Be accurate, beginner-friendly and clear.
"""

# ==================================================
# 16. SEND QUESTION AND GENERATE AI RESPONSE
# ==================================================

st.subheader("💬 Ask Your Programming Question")

with st.form("question_form", clear_on_submit=True):

    user_input = st.text_area(
        "Enter your question",
        key="prompt_box",
        height=120,
        placeholder="Example: Write a Python program to check palindrome."
    )

    send_button = st.form_submit_button(
        "Send Question 🚀",
        use_container_width=True
    )

if send_button and user_input.strip():

    final_question = user_input.strip()

    if uploaded_context:

        final_question += (
            "\n\nUploaded file content:\n"
            + uploaded_context[:20000]
        )

    save_message(username, "user", final_question)

    st.session_state.messages.append({
        "role": "user",
        "content": final_question
    })

    with st.spinner("🤖 AI is thinking..."):

        try:

            response = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt
                    }
                ] + st.session_state.messages[-21:],
                max_completion_tokens=2048
            )

            answer = response.choices[0].message.content

            if not answer:

                answer = "The AI did not return a response. Please try again."

            save_message(username, "assistant", answer)

            st.session_state.messages.append({
                "role": "assistant",
                "content": answer
            })

            st.rerun()

        except Exception as error:

            st.error(f"AI Error: {error}")

# ==================================================
# 17. VOICE RESPONSE
# ==================================================

if voice_response and st.session_state.messages:

    last_message = st.session_state.messages[-1]

    if last_message["role"] == "assistant":

        response_hash = hashlib.sha256(
            last_message["content"].encode()
        ).hexdigest()

        if st.session_state.get("last_tts_hash") != response_hash:

            try:

                speech = gTTS(
                    text=last_message["content"][:4000],
                    lang="en"
                )

                audio_buffer = BytesIO()
                speech.write_to_fp(audio_buffer)

                st.session_state.last_tts_audio = audio_buffer.getvalue()
                st.session_state.last_tts_hash = response_hash

            except Exception as error:

                st.warning(f"Voice generation unavailable: {error}")

        if st.session_state.get("last_tts_audio"):

            st.subheader("🔊 AI Voice Response")

            st.audio(
                st.session_state.last_tts_audio,
                format="audio/mp3"
            )

# ==================================================
# 18. PISTON RUNTIME DETECTION
# ==================================================

@st.cache_data(ttl=60, show_spinner=False)
def get_piston_runtimes(api_url):

    response = requests.get(
        f"{api_url}/runtimes",
        timeout=15
    )

    response.raise_for_status()

    return response.json()


def find_runtime(selected_language, runtimes):

    aliases, extension = LANGUAGE_CONFIG[selected_language]

    aliases = [x.lower() for x in aliases]

    for runtime in runtimes:

        runtime_name = runtime.get("language", "").lower()

        runtime_aliases = [
            x.lower()
            for x in runtime.get("aliases", [])
        ]

        if runtime_name in aliases:
            return runtime

        if any(alias in aliases for alias in runtime_aliases):
            return runtime

    return None

# ==================================================
# 19. SQL EXECUTION
# ==================================================

def run_sql(sql_code):

    if "sql_connection" not in st.session_state:

        st.session_state.sql_connection = sqlite3.connect(
            ":memory:",
            check_same_thread=False
        )

    connection = st.session_state.sql_connection

    cursor = connection.cursor()

    cursor.execute(sql_code)

    if cursor.description:

        columns = [
            description[0]
            for description in cursor.description
        ]

        rows = cursor.fetchall()

        if rows:

            st.subheader("📤 SQL Query Result")

            st.dataframe(
                [
                    dict(zip(columns, row))
                    for row in rows
                ],
                use_container_width=True
            )

        else:

            st.info("Query executed. No rows returned.")

    else:

        connection.commit()

        st.success("SQL statement executed successfully!")

# ==================================================
# 20. HTML AND CSS PREVIEW
# ==================================================

def preview_html(code):

    st.subheader("🌐 HTML Preview")

    render_html(
        code,
        height=500,
        scrolling=True
    )


def preview_css(code):

    page = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
        {code}
        </style>
    </head>
    <body>
        <h1>CSS Preview</h1>
        <p>This is a sample paragraph.</p>
        <button>Sample Button</button>
    </body>
    </html>
    """

    st.subheader("🎨 CSS Preview")

    render_html(
        page,
        height=400,
        scrolling=True
    )

# ==================================================
# 21. ONLINE CODE COMPILER
# ==================================================

st.divider()

st.header("💻 Online Code Compiler")

st.write(
    "Write, test and execute programs in supported languages."
)

with st.expander("Open Code Editor", expanded=True):

    compiler_language = st.selectbox(
        "Select Compiler Language",
        LANGUAGES,
        key="compiler_language"
    )

    aliases, extension = LANGUAGE_CONFIG[compiler_language]

    if compiler_language == "Java":

        default_code = """
class Main {
    public static void main(String[] args) {
        System.out.println("Hello World");
    }
}
"""

    elif compiler_language == "Python":

        default_code = 'print("Hello World")'

    elif compiler_language == "C":

        default_code = """
#include <stdio.h>

int main() {
    printf("Hello World");
    return 0;
}
"""

    elif compiler_language == "C++":

        default_code = """
#include <iostream>
using namespace std;

int main() {
    cout << "Hello World";
    return 0;
}
"""

    elif compiler_language == "JavaScript":

        default_code = 'console.log("Hello World");'

    elif compiler_language == "HTML":

        default_code = """
<!DOCTYPE html>
<html>
<head>
    <title>My Page</title>
</head>
<body>
    <h1>Hello World</h1>
</body>
</html>
"""

    elif compiler_language == "CSS":

        default_code = """
body {
    background-color: lightblue;
    text-align: center;
}

h1 {
    color: navy;
}
"""

    elif compiler_language == "SQL":

        default_code = """
CREATE TABLE students (
    id INTEGER,
    name TEXT
);

INSERT INTO students VALUES (1, 'Mohitha');

SELECT * FROM students;
"""

    else:

        default_code = ""

    code = st.text_area(
        "Write your code here",
        height=280,
        key="compiler_code",
        placeholder="Write your program here...",
        value=default_code
    )

    stdin_value = st.text_area(
        "Program Input (stdin)",
        height=80,
        key="compiler_input",
        placeholder="Enter input if required..."
    )

    st.download_button(
        "⬇️ Download Code",
        data=code,
        file_name=f"program.{extension}",
        mime="text/plain",
        use_container_width=True
    )

    run_button = st.button(
        "▶️ Run Code",
        use_container_width=True
    )

    if run_button:

        if not code.strip():

            st.warning("Please enter some code.")

        elif compiler_language == "HTML":

            preview_html(code)

        elif compiler_language == "CSS":

            preview_css(code)

        elif compiler_language == "SQL":

            try:

                run_sql(code)

            except sqlite3.Error as error:

                st.error(f"SQL Error: {error}")

        elif not PISTON_API_URL:

            st.error(
                "Piston is not configured. "
                "Set PISTON_API_URL in your .env file."
            )

        else:

            try:

                with st.spinner("Compiling and executing..."):

                    runtimes = get_piston_runtimes(
                        PISTON_API_URL
                    )

                    runtime = find_runtime(
                        compiler_language,
                        runtimes
                    )

                    if runtime is None:

                        st.error(
                            f"{compiler_language} is not installed "
                            "on your Piston server. "
                            "Install a compatible runtime first."
                        )

                    else:

                        extension = LANGUAGE_CONFIG[
                            compiler_language
                        ][1]

                        if compiler_language == "Java":

                            filename = "Main.java"

                        else:

                            filename = f"main.{extension}"

                        execution_response = requests.post(
                            f"{PISTON_API_URL}/execute",
                            headers={
                                 "Authorization": PISTON_API_KEY
                            },
                        json={
                             "language": runtime["language"],
                             "version": runtime["version"],
                             "files": [
                            {
                                 "name": filename,
                                 "content": code
                            }
                        ],
                        "stdin": stdin_value,
                        "run_timeout": 3000,
                        "compile_timeout": 10000
                    },
                    timeout=30
                )


                        if not execution_response.ok:

                            st.error(
                                f"Piston Error: "
                                f"{execution_response.status_code}"
                            )

                            st.code(execution_response.text)

                        else:

                            result = execution_response.json()

                            compile_result = result.get(
                                "compile",
                                {}
                            )

                            run_result = result.get(
                                "run",
                                {}
                            )

                            if compile_result:

                                st.subheader("🔧 Compiler Output")

                                st.code(
                                    compile_result.get("output")
                                    or compile_result.get("stderr")
                                    or "Compilation completed."
                                )

                            st.subheader("📤 Program Output")

                            output = run_result.get(
                                "output",
                                ""
                            )

                            st.code(
                                output if output else "No output"
                            )

                            if run_result.get("stderr"):

                                st.error(
                                    run_result["stderr"]
                                )

                            st.write(
                                "Exit code:",
                                run_result.get("code")
                            )

                            if run_result.get("code") == 0:

                                st.success(
                                    "Program executed successfully!"
                                )

                            elif run_result.get("code") is not None:

                                st.warning(
                                    "Program finished with an error."
                                )

            except requests.exceptions.ConnectionError:

                st.error(
                    "Cannot connect to Piston. "
                    "Check whether your Piston server is running."
                )

            except requests.exceptions.Timeout:

                st.error(
                    "The compiler server took too long to respond."
                )

            except Exception as error:

                st.error(f"Compiler error: {error}")

# ==================================================
# 22. FOOTER
# ==================================================

st.divider()

st.markdown("""
### 🤖 AI-Assisted Programming Language Chatbot

**Technologies Used**

- Python
- Streamlit
- Groq AI
- SQLite
- Piston API
- gTTS
- Speech Recognition

**Features:** AI Code Generation | Code Explanation |
Debugging | Code Execution | Voice Assistance

""")

st.caption(
    "AI-Assisted Programming Language Chatbot | "
    "Final Project Version"
)
