# ============================================================
#  Modified Project Title  : AI-Based Smart Evaluation System (Final)
#  School Name             : Krishnaveni Concept School, Tandur
#  Developed By            : P.Manideepa, Grade 8
# ============================================================
# Save as: SmartAIBasedEvaluationSystem_Modified.py
# Requires: tkinter, easyocr, sentence-transformers, pandas
# Optional for PDF: reportlab
# Install (use Python 3.10/3.11):
# py -m pip install opencv-python easyocr sentence-transformers pandas numpy reportlab
# py -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
# ============================================================

import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
import os
import easyocr

from spellchecker import SpellChecker

import difflib
import pandas as pd
from sentence_transformers import SentenceTransformer, util
import sys

# Optional PDF generation libs (used if available)
try:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    from reportlab.lib import colors
    from reportlab.lib.units import inch
    REPORTLAB_AVAILABLE = True
except Exception:
    REPORTLAB_AVAILABLE = False

# ----------------------
# Initialize models
# ----------------------
reader = easyocr.Reader(['en'])
model = SentenceTransformer('all-MiniLM-L6-v2')

spell = SpellChecker()

# ----------------------
# Styles & Globals
# ----------------------
BG = "#f5f7fa"
TITLE_FG = "#0047AB"
TITLE_FONT = ("Arial Black", 22, "bold")
SCHOOL_FONT = ("Arial", 15, "bold")
FOOTER_FONT = ("Arial", 12, "bold")
OUTPUT_FONT = ("Consolas", 11)
BTN_FONT = ("Arial", 11, "bold")

COLOR_UPLOAD = "#4CAF50"
COLOR_BULK = "#2196F3"
COLOR_EVAL = "#FF9800"
COLOR_REPORT = "#673AB7"
COLOR_REFRESH = "#009688"
COLOR_EXIT = "#E53935"
COLOR_NEXT = "#607D8B"

# Footer text requested to match the project signature
FOOTER_TEXT = "Project Designed by P.Manideepa .Grade 8"

# App state
key_file = None
student_files = []
results = []

# Fixed credentials
FIXED_USERNAME = "teacher"
FIXED_PASSWORD = "teacher123"
QUESTION_MARKS = {}



# ----------------------
# Utility: text extraction (for Q&A evaluation)
# ----------------------
def extract_text(filepath):
    if filepath.lower().endswith(".txt"):
        with open(filepath, "r", encoding="utf-8") as f:
            return f.read()
    result = reader.readtext(filepath, detail=0, paragraph=True)
    return " ".join(result)
# ----------------------
# STEP 1A: Split text into question-wise blocks
# ----------------------
def split_into_questions(text):
    """
    Expected format:
    Q1: answer...
    Q2: answer...
    """
    questions = {}
    current_q = None
    buffer = []

    for line in text.splitlines():
        line = line.strip()
        if line.lower().startswith("q") and ":" in line:
            if current_q:
                questions[current_q] = " ".join(buffer).strip()
            current_q = line.split(":")[0].strip()
            buffer = [line.split(":", 1)[1].strip()]
        else:
            if current_q:
                buffer.append(line)

    if current_q:
        questions[current_q] = " ".join(buffer).strip()

    return questions
#----------------------------------------
#split each answer into points
def split_into_points(answer_text):
    """
    Splits answer into meaningful concept points.
    Handles commas and 'and' correctly.
    """
    text = answer_text.lower()

    # Normalize conjunctions
    text = text.replace(" and ", ",")

    # Split into points
    points = [p.strip() for p in text.split(",") if len(p.strip()) > 3]

    return points

#-----Incomplete format question and asnwers
def is_incomplete_answer(student_answer, key_answer):
    """
    Returns True if student answer is clearly incomplete
    """
    stu_words = student_answer.strip().split()
    key_words = key_answer.strip().split()

    # If student wrote very few words compared to key
    if len(stu_words) < max(3, len(key_words) * 0.4):
        return True

    return False
# 🔢 Marks allocation per question
QUESTION_MARKS = {
    "Q1": 5,
    "Q2": 3,
    "Q3": 2
}
def get_quality_feedback(q_score):
    """
    Phase 2B: Converts AI score into quality & feedback
    """
    if q_score >= 0.85:
        return "Excellent", "Concept clearly explained"
    elif q_score >= 0.65:
        return "Good", "Answer mostly correct"
    elif q_score >= 0.40:
        return "Average", "Partial understanding shown"
    else:
        return "Poor", "Needs improvement"

# ----------------------
# SPELLING MISTAKE COUNTER (Phase 2D)
# ----------------------
def count_spelling_mistakes(text):
    """
    Very simple spelling checker:
    counts words that contain non-alphabet characters or are too short
    (safe & offline – no extra libraries)
    """
    words = text.split()
    mistakes = 0

    for w in words:
        clean = w.strip(".,!?;:()[]{}").lower()

        if len(clean) < 3:
            continue

        # basic spelling rule
        if not clean.isalpha():
            mistakes += 1

    return mistakes
#helper function for spell check
import re

def count_spelling_mistakes(text):
    """
    Counts spelling mistakes using English dictionary
    """
    words = re.findall(r"[a-zA-Z]+", text.lower())
    misspelled = spell.unknown(words)
    return len(misspelled)

    total_spelling_mistakes = 0

# ----------------------
# Q&A AI evaluation (existing algorithm)
# ----------------------
def bulk_evaluate_internal(key_path, student_paths, output_widget, progress_parent=None):
    global results
    results = []

    if not key_path or not student_paths:
        messagebox.showwarning("Missing Files", "Upload Answer Key & Student Sheets!")
        return

    key_text = extract_text(key_path)
    key_qna = split_into_questions(key_text)

    total = len(student_paths)
    if progress_parent:
        progressbar, percent_label = progress_parent
        progressbar["maximum"] = total

    for count, stu_file in enumerate(student_paths, start=1):
        try:
            student_text = extract_text(stu_file)
        except Exception:
            student_text = ""

        student_qna = split_into_questions(student_text)

        question_output = []
        question_scores = []
        total_spelling_mistakes = 0   # ✅ CORRECT PLACE

        # 🔹 QUESTION-WISE LOOP
        for q_no, key_ans in key_qna.items():
            stu_ans = student_qna.get(q_no, "").strip()
            max_marks = QUESTION_MARKS.get(q_no, 1)

            # 🔹 Count spelling mistakes (Phase 2D)
            mistakes = count_spelling_mistakes(stu_ans)
            total_spelling_mistakes += mistakes

            # ❌ No answer
            if not stu_ans:
                q_score = 0.0

            # ❌ Incomplete answer
            elif len(stu_ans) < 0.4 * len(key_ans):
                q_score = 0.0

            else:
                key_points = split_into_points(key_ans)
                stu_points = split_into_points(stu_ans)

                matched_points = 0

                # ✅ POINT-WISE MATCHING (Phase 1B)
                for kp in key_points:
                    kp_embed = model.encode(kp, convert_to_tensor=True)
                    point_matched = False

                    for sp in stu_points:
                        sp_embed = model.encode(sp, convert_to_tensor=True)
                        sim = util.pytorch_cos_sim(kp_embed, sp_embed).item()
                        if sim >= 0.6:
                            point_matched = True
                            break

                    if point_matched:
                        matched_points += 1

                point_score = matched_points / len(key_points) if key_points else 0.0

                # 🔹 SEMANTIC SCORE (Phase 1A)
                key_embed = model.encode(key_ans, convert_to_tensor=True)
                stu_embed = model.encode(stu_ans, convert_to_tensor=True)
                semantic_score = util.pytorch_cos_sim(key_embed, stu_embed).item()

                # 🔹 HYBRID SCORE (Phase 2A)
                q_score = (point_score * 0.6) + (semantic_score * 0.4)

                # 🔹 SAFETY BOOST (Phase 1C)
                if semantic_score >= 0.75 and q_score < 0.6:
                    q_score = max(q_score, semantic_score * 0.7)

            awarded_marks = q_score * max_marks
            question_scores.append(awarded_marks)

            quality, feedback = get_quality_feedback(q_score)

            question_output.append(
                f"{q_no} Score: {q_score * 100:.2f}%  →  {awarded_marks:.2f}/{max_marks}\n"
                f"   Quality: {quality} | Feedback: {feedback}"
            )

        # 🔹 FINAL MARKS
        total_awarded = sum(question_scores)
        total_max_marks = sum(QUESTION_MARKS.get(q, 1) for q in key_qna.keys())
        final_score = (total_awarded / total_max_marks) * 100 if total_max_marks else 0.0

        # 🔻 SPELLING PENALTY (Phase 2D)
        penalty_marks = 0
        if total_spelling_mistakes >= 15:
            penalty_marks = 3
        elif total_spelling_mistakes >= 10:
            penalty_marks = 2
        elif total_spelling_mistakes >= 5:
            penalty_marks = 1

        final_score_after_penalty = max(final_score - penalty_marks, 0)
        secured_after_penalty = max(total_awarded - penalty_marks, 0)


        roll_no = os.path.basename(stu_file).split('.')[0]

        result_text = (
            f"Roll No: {roll_no}\n"
            + "\n".join(question_output)
            + "\n----------------------------------\n"
            + f"Spelling Mistakes: {total_spelling_mistakes}\n"
            + f"Spelling Penalty: -{penalty_marks} mark(s)\n"
            + f"Final Marks after Penalty: "
            + f"{secured_after_penalty:.2f}/{total_max_marks} "
            + f"({final_score_after_penalty:.2f}%)\n"
            + "==================================================\n"
                )

        output_widget.insert(tk.END, result_text)
        output_widget.see(tk.END)

        results.append({
            "Roll No": roll_no,
            "Final Marks": round(final_score_after_penalty, 2)
        })

        if progress_parent:
            progressbar["value"] = count
            percent_label.config(text=f"{int((count / total) * 100)}%")
            progressbar.update_idletasks()

    messagebox.showinfo(
        "Done",
        "Phase 2A + 2D: Marks-Based Evaluation with Spelling Penalty Completed Successfully!"
    )

# ----------------------
# Report generation (PDF preferred)
# ----------------------
def generate_report_to_file(parent_window):
    global results
    if not results:
        messagebox.showwarning("No Data", "No evaluations available to save!")
        return

    save_path = filedialog.asksaveasfilename(
        parent=parent_window,
        defaultextension=".pdf",
        filetypes=[("PDF file", "*.pdf"), ("Excel file (CSV)", "*.csv")]
    )
    if not save_path:
        return

    if save_path.lower().endswith(".pdf"):
        if not REPORTLAB_AVAILABLE:
            fallback_path = os.path.splitext(save_path)[0] + ".csv"
            pd.DataFrame(results).to_csv(fallback_path, index=False)
            messagebox.showwarning(
                "reportlab missing",
                "reportlab not installed. CSV saved instead."
            )
            return

        try:
            # 🔹 Create DataFrame
            df = pd.DataFrame(results)

            # 🔹 Sort by marks (highest first)
            df = df.sort_values(by="Final Marks", ascending=False).reset_index(drop=True)

            # 🔹 Add Rank column
            df["Rank"] = df.index + 1

            # 🔹 Reorder columns
            df = df[["Rank", "Roll No", "Final Marks"]]

            # 🔹 Create PDF
            c = canvas.Canvas(save_path, pagesize=letter)
            width, height = letter

            c.setFont("Helvetica-Bold", 16)
            c.drawString(40, height - 50, "AI-Based Smart Evaluation System - Report")

            c.setFont("Helvetica", 10)
            c.drawString(40, height - 70, "Krishnaveni Concept School, Tandur")
            c.line(40, height - 75, width - 40, height - 75)

            # 🔹 Table layout
            x_offset = 40
            y_offset = height - 100
            row_height = 18

            c.setFont("Helvetica-Bold", 11)
            c.drawString(x_offset, y_offset, "Rank")
            c.drawString(x_offset + 60, y_offset, "Roll No")
            c.drawString(x_offset + 200, y_offset, "Final Marks")
            y_offset -= row_height

            c.setFont("Helvetica", 10)

            # 🔹 IMPORTANT FIX → iterate over df (not results)
            for _, row in df.iterrows():
                if y_offset < 60:
                    c.showPage()
                    y_offset = height - 60
                    c.setFont("Helvetica-Bold", 11)
                    c.drawString(x_offset, y_offset, "Rank")
                    c.drawString(x_offset + 60, y_offset, "Roll No")
                    c.drawString(x_offset + 200, y_offset, "Final Marks")
                    y_offset -= row_height
                    c.setFont("Helvetica", 10)

                c.drawString(x_offset, y_offset, str(row["Rank"]))
                c.drawString(x_offset + 60, y_offset, str(row["Roll No"]))
                c.drawString(x_offset + 200, y_offset, str(row["Final Marks"]))
                y_offset -= row_height

            # 🔹 Footer
            c.setFont("Helvetica-Oblique", 9)
            c.drawString(40, 30, FOOTER_TEXT)

            c.save()
            messagebox.showinfo("Report Generated", f"PDF saved to:\n{save_path}")

        except Exception as e:
            messagebox.showerror("PDF Error", f"Failed to create PDF: {e}")

    else:
        # CSV save (unchanged)
        try:
            pd.DataFrame(results).to_csv(save_path, index=False)
            messagebox.showinfo("Report Generated", f"CSV saved to:\n{save_path}")
        except Exception as e:
            messagebox.showerror("Save Error", f"Failed to save file: {e}")

# ----------------------
# UI Windows (main + QA only)
# ----------------------
def open_main_window():
    root = tk.Tk()
    root.title("AI-Based Smart Evaluation System")
    root.geometry("1000x800")
    root.configure(bg=BG)

    # Title: Project then School
    title = tk.Label(root, text="AI-Based Smart Evaluation System", font=TITLE_FONT, fg=TITLE_FG, bg=BG)
    title.pack(pady=10)
    school_label = tk.Label(root, text="Krishnaveni Concept School, Tandur", font=SCHOOL_FONT, fg=TITLE_FG, bg=BG)
    school_label.pack()

    # Login frame
    login_frame = tk.Frame(root, bg=BG)
    login_frame.pack(pady=40)

    tk.Label(login_frame, text="Teacher Login", font=("Arial", 14, "bold"), bg=BG).grid(row=0, column=0, columnspan=2,
                                                                                       pady=10)
    tk.Label(login_frame, text="Username:", font=("Arial", 11), bg=BG).grid(row=1, column=0, sticky="e", padx=5, pady=5)
    username_entry = tk.Entry(login_frame, font=("Arial", 11))
    username_entry.grid(row=1, column=1, padx=5, pady=5)
    tk.Label(login_frame, text="Password:", font=("Arial", 11), bg=BG).grid(row=2, column=0, sticky="e", padx=5, pady=5)
    password_entry = tk.Entry(login_frame, font=("Arial", 11), show="*")
    password_entry.grid(row=2, column=1, padx=5, pady=5)

    def attempt_login():
        u = username_entry.get().strip()
        p = password_entry.get().strip()
        if u == FIXED_USERNAME and p == FIXED_PASSWORD:
            root.withdraw()
            open_main_menu(root)
        else:
            messagebox.showerror("Login Failed", "Invalid credentials. Please try again.")

    tk.Button(login_frame, text="Login", width=12, command=attempt_login, bg=COLOR_EVAL, fg="white", font=BTN_FONT).grid(
        row=3, column=0, columnspan=2, pady=15)

    # Footer and exit
    footer = tk.Label(root, text=FOOTER_TEXT, font=FOOTER_FONT, fg="#333333", bg=BG)
    footer.pack(side=tk.BOTTOM, pady=10)
    bottom_frame = tk.Frame(root, bg=BG)
    bottom_frame.pack(pady=10)
    tk.Button(bottom_frame, text="Exit App", width=15, command=root.destroy, bg=COLOR_EXIT, fg="white",
              font=BTN_FONT).grid(row=0, column=1, padx=20)

    root.mainloop()


def open_main_menu(parent_root):
    menu_win = tk.Toplevel(parent_root)
    menu_win.title("AI-Based Smart Evaluation System - Menu")
    menu_win.geometry("1000x800")
    menu_win.configure(bg=BG)

    title = tk.Label(menu_win, text="AI-Based Smart Evaluation System", font=TITLE_FONT, fg=TITLE_FG, bg=BG)
    title.pack(pady=8)
    school_label = tk.Label(menu_win, text="Krishnaveni Concept School, Tandur", font=SCHOOL_FONT, fg=TITLE_FG, bg=BG)
    school_label.pack()

    # footer slightly up to make buttons appear lower
    footer = tk.Label(menu_win, text=FOOTER_TEXT, font=FOOTER_FONT, fg="#333333", bg=BG)
    footer.pack(pady=6)

    frame = tk.Frame(menu_win, bg=BG)
    frame.pack(expand=True)

    # Only keep Question & Answer evaluation option (OMR button removed)
    def goto_qa():
        menu_win.withdraw()
        open_qa_window(menu_win)

    tk.Button(frame, text="Evaluate Question & Answer Sheets", width=35, command=goto_qa,
              bg=COLOR_BULK, fg="white", font=BTN_FONT).pack(pady=8)

    bottom = tk.Frame(menu_win, bg=BG)
    bottom.pack(side=tk.BOTTOM, pady=16)
    tk.Button(bottom, text="Back", width=15, command=lambda: (menu_win.destroy(), parent_root.deiconify()),
              bg=COLOR_REFRESH, fg="white", font=BTN_FONT).grid(row=0, column=0, padx=10)
    # Add a Thank You button that opens the requested window
    tk.Button(bottom, text="Thank You", width=15, command=lambda: open_thank_you(menu_win),
              bg=COLOR_NEXT, fg="white", font=BTN_FONT).grid(row=0, column=1, padx=10)
    tk.Button(bottom, text="Exit", width=15, command=parent_root.destroy, bg=COLOR_EXIT, fg="white",
              font=BTN_FONT).grid(row=0, column=2, padx=10)
#####
def open_marks_allocation_window(parent):
    global QUESTION_MARKS
    QUESTION_MARKS = {}

    win = tk.Toplevel(parent)
    win.title("Questions & Marks Allocation")
    win.geometry("400x450")
    win.configure(bg="#f5f5f5")

    tk.Label(
        win,
        text="Enter Number of Questions",
        font=("Arial", 12, "bold"),
        bg="#f5f5f5"
    ).pack(pady=10)

    q_count_entry = tk.Entry(win, width=10)
    q_count_entry.pack(pady=5)

    frame = tk.Frame(win, bg="#f5f5f5")
    frame.pack(pady=10)

    entries = {}

    # ---------------- GENERATE INPUT FIELDS ----------------
    def generate_fields():
        for widget in frame.winfo_children():
            widget.destroy()
        entries.clear()

        try:
            count = int(q_count_entry.get())
            if count <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Enter a valid positive number")
            return

        for i in range(1, count + 1):
            tk.Label(
                frame,
                text=f"Marks for Q{i}:",
                bg="#f5f5f5"
            ).grid(row=i, column=0, padx=5, pady=5)

            e = tk.Entry(frame, width=10)
            e.grid(row=i, column=1, padx=5, pady=5)
            entries[f"Q{i}"] = e

    # ---------------- SAVE MARKS ----------------
    def save_marks():
        for q, entry in entries.items():
            value = entry.get().strip()

            if not value:
                messagebox.showerror("Error", f"Marks cannot be empty for {q}")
                return

            if not value.isdigit():
                messagebox.showerror("Error", f"Please Enter Valid Marks for {q}")
                return

            marks = int(value)

            if marks <= 0:
                messagebox.showerror("Error", f"Marks must be greater than 0 for {q}")
                return

            QUESTION_MARKS[q] = marks

        messagebox.showinfo("Saved", "Question marks saved successfully")
        win.destroy()

    # ---------------- BUTTONS ----------------
    tk.Button(
        win,
        text="Assign Marks",
        command=generate_fields,
        bg="#3F51B5",
        fg="white",
        font=("Arial", 11, "bold"),
        width=20
    ).pack(pady=10)

    tk.Button(
        win,
        text="Save Marks",
        command=save_marks,
        bg="green",
        fg="white",
        font=("Arial", 11, "bold"),
        width=20
    ).pack(pady=10)

##Second Window 
def open_qa_window(prev_window):
    global key_file, student_files, results
    key_file = None
    student_files = []
    results = []

    qa_win = tk.Toplevel(prev_window)
    qa_win.title("Evaluate Question & Answer Sheets")
    qa_win.geometry("1000x800")
    qa_win.configure(bg=BG)

    # ---------------- HEADER ----------------
    tk.Label(
        qa_win,
        text="AI-Based Smart Evaluation System",
        font=TITLE_FONT,
        fg=TITLE_FG,
        bg=BG
    ).pack(pady=8)

    tk.Label(
        qa_win,
        text="Krishnaveni Concept School, Tandur",
        font=SCHOOL_FONT,
        fg=TITLE_FG,
        bg=BG
    ).pack()

    # ---------------- UPLOAD BUTTONS ----------------
    upload_frame = tk.Frame(qa_win, bg=BG)
    upload_frame.pack(pady=10)

    tk.Button(
        upload_frame,
        text="Upload Answer Key (Image/Text)",
        width=28,
        command=lambda: upload_key_any(qa_win),
        bg=COLOR_UPLOAD,
        fg="white",
        font=BTN_FONT
    ).grid(row=0, column=0, padx=8)

    tk.Button(
        upload_frame,
        text="Upload Student Sheets (Bulk)",
        width=28,
        command=lambda: upload_students_any(qa_win),
        bg=COLOR_BULK,
        fg="white",
        font=BTN_FONT
    ).grid(row=0, column=1, padx=8)

    # ---------------- OUTPUT BOX ----------------
    output_box = scrolledtext.ScrolledText(
        qa_win,
        wrap=tk.WORD,
        width=115,
        height=14,
        font=OUTPUT_FONT
    )
    output_box.pack(padx=10, pady=10, fill="both", expand=True)

    # ---------------- PROGRESS BAR ----------------
    loading_frame = tk.Frame(qa_win, bg=BG)
    loading_frame.pack(pady=5)

    progress = ttk.Progressbar(
        loading_frame,
        orient="horizontal",
        length=320,
        mode="determinate"
    )
    progress.grid(row=0, column=0, padx=10)

    percent_label = tk.Label(
        loading_frame,
        text="0%",
        font=("Arial", 12, "bold"),
        bg=BG
    )
    percent_label.grid(row=0, column=1)

    # ---------------- ACTION BUTTONS ----------------
    action_frame = tk.Frame(qa_win, bg=BG)
    action_frame.pack(pady=10)

    # ✅ CORRECT PLACE FOR QUESTIONS & MARKS BUTTON
    tk.Button(
        action_frame,
        text="Questions & Marks Allocation",
        width=28,
        command=lambda: open_marks_allocation_window(qa_win),
        bg="#9C27B0",
        fg="white",
        font=BTN_FONT
    ).grid(row=0, column=0, padx=10)

    tk.Button(
        action_frame,
        text="Evaluate",
        width=18,
        command=lambda: evaluate_qa_action(output_box, progress, percent_label),
        bg=COLOR_EVAL,
        fg="white",
        font=BTN_FONT
    ).grid(row=0, column=1, padx=10)

    tk.Button(
        action_frame,
        text="Generate Report (PDF)",
        width=20,
        command=lambda: generate_report_to_file(qa_win),
        bg=COLOR_REPORT,
        fg="white",
        font=BTN_FONT
    ).grid(row=0, column=2, padx=10)

    # ---------------- FOOTER ----------------
    tk.Label(
        qa_win,
        text=FOOTER_TEXT,
        font=FOOTER_FONT,
        fg="#333333",
        bg=BG
    ).pack(pady=6)

    # ---------------- BOTTOM NAVIGATION ----------------
    bottom = tk.Frame(qa_win, bg=BG)
    bottom.pack(side=tk.BOTTOM, pady=10)
    #####
    tk.Button(
    bottom,
    text="Back",
    width=14,
    command=lambda: (qa_win.destroy(), prev_window.deiconify()),
    bg=COLOR_REFRESH,
    fg="white",
    font=BTN_FONT
        ).grid(row=0, column=0, padx=6)

    tk.Button(
    bottom,
    text="Thank You",
    width=14,
    command=lambda: (qa_win.withdraw(), open_thank_you(qa_win)),
    bg=COLOR_NEXT,
    fg="white",
    font=BTN_FONT
        ).grid(row=0, column=1, padx=6)


    tk.Button(
        bottom,
        text="Exit",
        width=14,
        command=prev_window.destroy,
        bg=COLOR_EXIT,
        fg="white",
        font=BTN_FONT
    ).grid(row=0, column=2, padx=6)


    def upload_key_any(parent):
        global key_file
        key_file = filedialog.askopenfilename(parent=parent,
                                              filetypes=[("Image/Text Files", "*.png *.jpg *.jpeg *.txt")])
        if key_file:
            messagebox.showinfo("Uploaded", f"Answer Key Uploaded:\n{os.path.basename(key_file)}")

    def upload_students_any(parent):
        global student_files
        student_files = filedialog.askopenfilenames(parent=parent, title="Select Multiple Student Sheets",
                                                    filetypes=[("Image/Text Files", "*.png *.jpg *.jpeg *.txt")])
        if student_files:
            messagebox.showinfo("Uploaded", f"{len(student_files)} Student Answer Sheets Uploaded")

    def evaluate_qa_action(output_widget, progbar, percent_lbl):
        global key_file, student_files
        if not key_file or not student_files:
            messagebox.showwarning("Missing Files", "Upload Answer Key & Student Sheets!")
            return
        output_widget.delete(1.0, tk.END)
        bulk_evaluate_internal(key_file, student_files, output_widget, progress_parent=(progbar, percent_lbl))


def open_thank_you(parent_window):
    """
    Thank you window as requested by the user:
    - Shows project name, next line school name
    - The exact thanks line: "Thanks to LEAD and KRISHNAVENI CONCEPT SCHOOL For Giving this Wonderful Opportunity"
    - Footer line: "Project Desihned by G.Manideepa .Grade 8"
    - Exit button closes the program safely
    """
    ty_win = tk.Toplevel(parent_window)
    ty_win.title("Thank You")
    ty_win.geometry("800x400")
    ty_win.configure(bg=BG)

    title = tk.Label(ty_win, text="AI-Based Smart Evaluation System", font=TITLE_FONT, fg=TITLE_FG, bg=BG)
    title.pack(pady=10)
    school_label = tk.Label(ty_win, text="Krishnaveni Concept School, Tandur", font=SCHOOL_FONT, fg=TITLE_FG, bg=BG)
    school_label.pack()

    # The exact thank you message requested
    msg_text = ("Thanks to LEAD and KRISHNAVENI CONCEPT SCHOOL Giving this Wonderful Opportunity")
    msg = tk.Label(ty_win, text=msg_text, font=("Arial", 14, "bold"), bg=BG, justify=tk.CENTER)
    msg.pack(pady=40)

    bottom = tk.Frame(ty_win, bg=BG)
    bottom.pack(pady=10)
    tk.Button(
    bottom,
    text="Back",
    width=15,
    command=lambda: (ty_win.destroy(), parent_window.deiconify()),
    bg=COLOR_REFRESH,
    fg="white",
    font=BTN_FONT
        ).grid(row=0, column=0, padx=10)

    

    # Exit button that closes the entire program safely
    def close_program():
        # Attempt graceful shutdown
        try:
            # If there's a Tk root, destroy it
            root = tk._default_root
            if root:
                root.destroy()
        except Exception:
            pass
        # Finally force exit
        os._exit(0)

    tk.Button(bottom, text="Exit", width=15, command=close_program, bg=COLOR_EXIT, fg="white",
              font=BTN_FONT).grid(row=0, column=1, padx=10)

    footer = tk.Label(ty_win, text=FOOTER_TEXT, font=FOOTER_FONT, fg="#333333", bg=BG)
    footer.pack(side=tk.BOTTOM, pady=10)


if __name__ == "__main__":
    open_main_window()
