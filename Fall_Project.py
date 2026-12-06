"""
Final Project
Vocabulary Quest - uses the Gemini API to teach vocabulary and quiz the user.
Author: Marvin Lew

The program asks for a language and a topic, has Gemini generate 10 vocabulary
words, gives a multiple-choice quiz on them, saves everything in an SQLite
database, and lets the user review saved results. The window is built on the
Window class from the starter code.
"""

import random
import sqlite3
import time
from getpass import getpass
from tkinter import *
from google import genai

# The Gemini client is created in the main block at the bottom, after the
# user enters their API key. The functions below use it through this name.
client = None

NUM_QUESTIONS = 5        # number of questions
LETTERS = "ABCD"         # labels for the 4 choices of each question
DB_NAME = "vocab_quest.db"

# If True, all saved results are erased every time the program starts.
# Set to False to keep results between runs.
RESET_ON_START = True


def ask_ai(prompt):
    """Send a prompt to Gemini and return the response text."""
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )
    return response.text


def is_language(language):
    """Ask Gemini whether the text is the name of a human language. Return True or False."""
    prompt = f"""
    Is "{language}" the name of a human language (for example Spanish or Japanese)?
    Countries, nationalities, places, etc do not count.
    Answer with only one word: YES or NO.
    """
    answer = ask_ai(prompt)
    return "YES" in answer.upper()


def is_topic(topic):
    """Ask Gemini whether the text is a real topic that vocabulary could be about. Return True or False."""
    prompt = f"""
    Is "{topic}" a real, clear topic that vocabulary words could be about
    (for example food, travel, school, or animals)?
    Single letters, random characters, and gibberish do not count.
    Answer with only one word: YES or NO.
    """
    answer = ask_ai(prompt)
    return "YES" in answer.upper()


def get_vocab(language, topic):
    """Ask Gemini for 10 vocabulary words and return them as a list of dictionaries.

    Each dictionary has the keys: word, translation, sentence, sentence_translation.
    """
    prompt = f"""
    Generate 10 vocabulary words in {language} about the topic "{topic}".
    Write exactly one word per line in this format, with no numbering and no extra text:
    word | English translation | example sentence | English translation of the sentence
    """
    text = ask_ai(prompt)

    words = []
    for line in text.strip().split("\n"):
        parts = line.split("|")
        if len(parts) == 4:   # skip any line that is not in the right format
            word = {
                "word": parts[0].strip(),
                "translation": parts[1].strip(),
                "sentence": parts[2].strip(),
                "sentence_translation": parts[3].strip()
            }
            words.append(word)
    return words


def get_quiz(words):
    """Ask Gemini for a multiple-choice quiz and return it as a list of dictionaries.

    Each dictionary has the keys: question (str), choices (list of 4 str),
    and answer (str, the text of the correct choice).
    """
    # Build a simple list of "word = translation" lines for the prompt
    word_list = ""
    for w in words:
        word_list += w["word"] + " = " + w["translation"] + "\n"

    prompt = f"""
    Here are vocabulary words:
    {word_list}
    Create {NUM_QUESTIONS} multiple-choice questions based only on these words.
    Mix these types: choose the correct English translation of a word,
    choose the word that completes a sentence (use _____ for the blank),
    and match a word with its meaning.
    Write exactly one question per line in this format, with no numbering and no extra text:
    question | choice 1 | choice 2 | choice 3 | choice 4 | correct choice (copied exactly)
    """
    text = ask_ai(prompt)

    quiz = []
    for line in text.strip().split("\n"):
        parts = line.split("|")
        for i in range(len(parts)):
            parts[i] = parts[i].strip()
        # Keep only lines that have a question, 4 choices, and a correct answer
        # that matches one of the choices
        if len(parts) == 6 and parts[5] in parts[1:5]:
            choices = parts[1:5]
            random.shuffle(choices)   # shuffles so the correct answer is not always in the same spot
            question = {"question": parts[0], "choices": choices, "answer": parts[5]}
            quiz.append(question)
    return quiz[:NUM_QUESTIONS]


def calculate_score(quiz, user_letters):
    """Compare the user's answer letters to the correct answers and return the score.

    quiz is the list of question dictionaries. user_letters is a string of
    letters such as "ABCDA", one per question. Returns the number correct.
    """
    score = 0
    for i in range(len(quiz)):
        chosen = quiz[i]["choices"][LETTERS.find(user_letters[i])]
        if chosen == quiz[i]["answer"]:
            score += 1
    return score


def reset_database():
    """Delete all saved sessions and words by dropping both tables."""
    conn = sqlite3.connect(DB_NAME, timeout=10)   # wait up to 10 seconds if the file is busy
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS words")
    cur.execute("DROP TABLE IF EXISTS sessions")
    conn.commit()
    conn.close()


def create_tables():
    """Create the sessions and words tables in the database if they do not exist yet."""
    conn = sqlite3.connect(DB_NAME, timeout=10)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            language TEXT,
            topic TEXT,
            score INTEGER,
            total INTEGER
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            word TEXT,
            translation TEXT,
            sentence TEXT,
            sentence_translation TEXT
        )
    """)
    conn.commit()
    conn.close()


def save_session(language, topic, words):
    """Save the language, topic, and vocabulary words. Return the new session's id.

    The quiz score starts empty (None) and is filled in later by save_score.
    """
    conn = sqlite3.connect(DB_NAME, timeout=10)
    cur = conn.cursor()
    cur.execute("INSERT INTO sessions (language, topic) VALUES (?, ?)", (language, topic))
    session_id = cur.lastrowid   # the id that SQLite gave to the new row
    for w in words:
        cur.execute("""
            INSERT INTO words (session_id, word, translation, sentence, sentence_translation)
            VALUES (?, ?, ?, ?, ?)
        """, (session_id, w["word"], w["translation"], w["sentence"], w["sentence_translation"]))
    conn.commit()
    conn.close()
    return session_id


def save_score(session_id, score, total):
    """Save the quiz score (score out of total) for an existing session."""
    conn = sqlite3.connect(DB_NAME, timeout=10)
    cur = conn.cursor()
    cur.execute("UPDATE sessions SET score = ?, total = ? WHERE id = ?",
                (score, total, session_id))
    conn.commit()
    conn.close()


def get_saved_results():
    """Read all saved sessions from the database, newest first.

    Returns a list of dictionaries with the keys: language, topic, score,
    total, and words (a list of dictionaries with word and translation).
    """
    conn = sqlite3.connect(DB_NAME, timeout=10)
    cur = conn.cursor()
    cur.execute("SELECT id, language, topic, score, total FROM sessions ORDER BY id DESC")
    rows = cur.fetchall()

    sessions = []
    for row in rows:
        cur.execute("SELECT word, translation FROM words WHERE session_id = ?", (row[0],))
        words = []
        for word_row in cur.fetchall():
            words.append({"word": word_row[0], "translation": word_row[1]})
        sessions.append({"language": row[1], "topic": row[2],
                         "score": row[3], "total": row[4], "words": words})
    conn.close()
    return sessions


class Window():
    """Main window for Vocabulary Quest (adapted from the starter code)."""

    def __init__(self):
        """Build all widgets in the window and start the GUI loop."""
        self.window = Tk()
        self.window.title("Vocabulary Quest")

        # Language and topic inputs
        self.my_label = Label(self.window, text="Language: ").grid(row=0, column=0, sticky=W)
        self.language_entry = Entry(self.window, width=20)
        self.language_entry.grid(row=0, column=1, sticky=W)
        self.topic_label = Label(self.window, text="Topic: ").grid(row=1, column=0, sticky=W)
        self.topic_entry = Entry(self.window, width=20)
        self.topic_entry.grid(row=1, column=1, sticky=W)

        # Buttons for Parts 1, 2, and 3
        Button(self.window, text="Learn Words", width=12,
               command=self.handle_learn).grid(row=2, column=0, sticky=W)
        Button(self.window, text="Take Quiz", width=12,
               command=self.handle_quiz).grid(row=2, column=1, sticky=W)
        Button(self.window, text="Saved Results", width=12,
               command=self.handle_review).grid(row=2, column=2, sticky=W)

        # Where the user types quiz answers (like ABCDA) and submits them
        self.answer_label = Label(self.window, text="Quiz answers: ").grid(row=3, column=0, sticky=W)
        self.answer_entry = Entry(self.window, width=20)
        self.answer_entry.grid(row=3, column=1, sticky=W)
        Button(self.window, text="Submit Quiz", width=12,
               command=self.handle_submit).grid(row=3, column=2, sticky=W)

        # Output area
        self.output = Text(self.window, width=75, height=22, wrap=WORD)
        self.output.grid(row=5, column=0, columnspan=3, sticky=W)

        # Data shared between the buttons
        self.words = []          # vocabulary list from Gemini
        self.quiz = []           # quiz questions from Gemini
        self.session_id = None   # database id of the current learning session

        self.window.mainloop()

    def handle_learn(self):
        """Read the language and topic, get vocab from Gemini, save it, and display it."""
        language = self.language_entry.get().strip()
        topic = self.topic_entry.get().strip()
        self.quiz = []   # any quiz in progress no longer matches the words

        # Make sure both boxes are filled in
        if language == "" or topic == "":
            self.output.delete("1.0", END)
            self.output.insert(END, "Please enter both a language and a topic.")
            return

        # Show a loading message right away, since Gemini takes a few seconds
        self.output.delete("1.0", END)
        self.output.insert(END, "Loading...\n")
        self.window.update()

        try:
            # Make sure the language box holds a real language before asking for words
            if not is_language(language):
                self.output.delete("1.0", END)
                self.output.insert(END, f"Error: '{language}' is not a language. "
                                        f"Please enter a language such as Spanish or Japanese.")
                return
            # Make sure the topic box holds a real topic before asking for words
            if not is_topic(topic):
                self.output.delete("1.0", END)
                self.output.insert(END, f"Error: '{topic}' is not a valid topic. "
                                        f"Please enter a topic such as food, travel, or school.")
                return
            words = get_vocab(language, topic)
            if len(words) < 10:
                self.output.delete("1.0", END)
                self.output.insert(END, "Gemini did not return 10 words. Please try again.")
                return
            self.words = words
            # Save the language, topic, and words to the database
            self.session_id = save_session(language, topic, self.words)
        except Exception as error:
            self.output.delete("1.0", END)
            self.output.insert(END, "Something went wrong. Please try again.\n")
            self.output.insert(END, f"Details: {error}")
            return

        # Display each word with its translation and example sentence
        self.output.delete("1.0", END)
        for w in self.words:
            self.output.insert(END, f"{w['word']} - {w['translation']}\n")
            self.output.insert(END, f"   {w['sentence']}\n")
            self.output.insert(END, f"   {w['sentence_translation']}\n\n")

    def handle_quiz(self):
        """Generate a quiz from the current vocabulary and display all the questions."""
        # The user must learn words before taking a quiz
        if len(self.words) == 0:
            self.output.delete("1.0", END)
            self.output.insert(END, "Click 'Learn Words' first so there is vocabulary to quiz on.")
            return

        self.output.delete("1.0", END)
        self.output.insert(END, "Creating your quiz...\n")
        self.window.update()

        try:
            quiz = get_quiz(self.words)
        except Exception as error:
            self.output.delete("1.0", END)
            self.output.insert(END, "Could not create the quiz. Please try again.\n")
            self.output.insert(END, f"Details: {error}")
            return

        if len(quiz) < NUM_QUESTIONS:
            self.output.delete("1.0", END)
            self.output.insert(END, "Gemini did not return enough questions. Click 'Take Quiz' again.")
            return
        self.quiz = quiz
        self.answer_entry.delete(0, END)
        self.show_quiz("")   # show the questions with no error message

    def show_quiz(self, error_message):
        """Display the instructions, an optional error message, and all the quiz questions."""
        self.output.delete("1.0", END)
        self.output.insert(END, f"Type your {len(self.quiz)} answers as letters "
                                f"(for example ABCDA), then click Submit Quiz.\n")
        if error_message != "":
            self.output.insert(END, error_message + "\n")   # error goes right under the instructions
        self.output.insert(END, "\n")

        # Show each question with its choices labeled A, B, C, D
        for i in range(len(self.quiz)):
            self.output.insert(END, f"{i + 1}. {self.quiz[i]['question']}\n")
            for j in range(4):
                self.output.insert(END, f"   {LETTERS[j]}. {self.quiz[i]['choices'][j]}\n")
            self.output.insert(END, "\n")

    def handle_submit(self):
        """Read the user's answers, calculate the score in Python, save it, and show the results."""
        if len(self.quiz) == 0:
            self.output.delete("1.0", END)
            self.output.insert(END, "Click 'Take Quiz' first to get a quiz.")
            return

        # Clean up the typed answers: uppercase, no spaces or commas
        answers = self.answer_entry.get().upper().replace(" ", "").replace(",", "")

        # Check that there is one valid letter for every question
        valid = len(answers) == len(self.quiz)
        for letter in answers:
            if letter not in LETTERS:
                valid = False
        if not valid:
            # Remove the old error first and pause briefly, then show the error again,
            # so the user can see that the program responded to the submit
            self.show_quiz("")
            self.window.update()
            time.sleep(0.2)
            self.show_quiz(f"Error: Please enter exactly {len(self.quiz)} letters using "
                           f"only A, B, C, or D.")
            return

        score = calculate_score(self.quiz, answers)
        save_score(self.session_id, score, len(self.quiz))   # save the score to the database
        self.answer_entry.delete(0, END)   # clear the answer box after submitting

        # Show the final score, then each question with the user's and the correct answer
        self.output.delete("1.0", END)
        self.output.insert(END, f"Final score: {score} / {len(self.quiz)} (saved)\n\n")
        for i in range(len(self.quiz)):
            q = self.quiz[i]
            chosen = q["choices"][LETTERS.find(answers[i])]
            correct_letter = LETTERS[q["choices"].index(q["answer"])]
            if chosen == q["answer"]:
                result = "Correct"
            else:
                result = "Wrong"
            self.output.insert(END, f"{i + 1}. {q['question']}\n")
            self.output.insert(END, f"   Your answer: {answers[i]}. {chosen} ({result})\n")
            self.output.insert(END, f"   Correct answer: {correct_letter}. {q['answer']}\n\n")

        self.quiz = []   # the quiz is finished, so it cannot be submitted twice

    def handle_review(self):
        """Show every saved session: language, topic, quiz score, and vocabulary words."""
        self.output.delete("1.0", END)

        sessions = get_saved_results()
        if len(sessions) == 0:
            self.output.insert(END, "No saved results yet. Click 'Learn Words' to get started.")
            return

        for s in sessions:
            self.output.insert(END, f"Language: {s['language'].title()} | "
                                    f"Topic: {s['topic'].title()}\n")
            if s["score"] is None:
                self.output.insert(END, "Quiz score: quiz not taken yet\n")
            else:
                self.output.insert(END, f"Quiz score: {s['score']} / {s['total']}\n")
            for w in s["words"]:
                self.output.insert(END, f"   {w['word']} - {w['translation']}\n")
            self.output.insert(END, "\n")


if __name__ == "__main__":
    # Ask for the key in the Terminal (typing is hidden), then connect
    API_KEY = getpass("Enter your Gemini API key: ")
    client = genai.Client(api_key=API_KEY)

    if RESET_ON_START:
        reset_database()   # start every run with no saved results
    create_tables()   # make sure the database tables exist
    main_window = Window()