import csv
import random
import tkinter as tk
from tkinter import ttk, messagebox
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class Question:
    unit: str
    topic: str
    prompt: str
    options: List[str]          # [A, B, C, D]
    answer_index: int           # 0=A, 1=B, 2=C, 3=D
    asked_count: int = 0        # used for "re-ask once only if wrong"


def load_questions_from_csv(csv_path: str) -> List[Question]:
    questions: List[Question] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        required_cols = {"unit", "topic", "prompt", "A", "B", "C", "D", "answer"}
        if not required_cols.issubset(set(reader.fieldnames or [])):
            raise ValueError(
                f"CSV must include columns: {sorted(required_cols)}\n"
                f"Found: {reader.fieldnames}"
            )

        for row in reader:
            unit = row["unit"].strip()
            topic = row["topic"].strip()
            prompt = row["prompt"].strip()

            opts = [row["A"].strip(), row["B"].strip(), row["C"].strip(), row["D"].strip()]
            ans = row["answer"].strip().upper()

            if ans not in ["A", "B", "C", "D"]:
                raise ValueError(f"Invalid answer '{ans}' for prompt: {prompt[:60]}... (must be A/B/C/D)")

            answer_index = {"A": 0, "B": 1, "C": 2, "D": 3}[ans]

            if not unit or not prompt:
                continue

            questions.append(Question(unit=unit, topic=topic, prompt=prompt, options=opts, answer_index=answer_index))

    return questions


class RetrievalQuizApp(tk.Tk):
    def __init__(self, csv_path: str = "questions.csv"):
        super().__init__()
        self.title("Retrieval Starter Quiz (J836)")
        self.geometry("860x560")
        self.resizable(False, False)

        try:
            self.all_questions: List[Question] = load_questions_from_csv(csv_path)
        except Exception as e:
            messagebox.showerror(
                "Question bank error",
                f"Could not load '{csv_path}'.\n\n{e}\n\n"
                "Make sure 'questions.csv' is in the same folder as this program."
            )
            raise

        self.units = sorted({q.unit for q in self.all_questions})

        self.selected_unit: tk.StringVar = tk.StringVar(value="")
        self.selected_topic: tk.StringVar = tk.StringVar(value="All topics")

        self.queue: List[Question] = []
        self.current: Optional[Question] = None

        self.total_initial: int = 0
        self.correct: int = 0
        self.attempted_first_time: int = 0

        self.selected_option: tk.IntVar = tk.IntVar(value=-1)

        self._build_start_screen()

    def _clear(self):
        for w in self.winfo_children():
            w.destroy()

    def _build_start_screen(self):
        self._clear()

        header = ttk.Label(self, text="Retrieval Starter Quiz", font=("Segoe UI", 18, "bold"))
        header.pack(pady=18)

        sub = ttk.Label(
            self,
            text="Pick a unit and (optionally) a topic. Questions randomise each time.",
            font=("Segoe UI", 11)
        )
        sub.pack(pady=6)

        frame = ttk.Frame(self)
        frame.pack(pady=18, padx=20, fill="x")

        ttk.Label(frame, text="Unit:", font=("Segoe UI", 11, "bold")).grid(row=0, column=0, sticky="w", padx=6, pady=8)
        unit_combo = ttk.Combobox(frame, state="readonly", values=self.units, textvariable=self.selected_unit, width=55)
        unit_combo.grid(row=0, column=1, sticky="w", padx=6, pady=8)
        unit_combo.bind("<<ComboboxSelected>>", self._on_unit_change)

        ttk.Label(frame, text="Topic:", font=("Segoe UI", 11, "bold")).grid(row=1, column=0, sticky="w", padx=6, pady=8)
        self.topic_combo = ttk.Combobox(frame, state="readonly", values=["All topics"], textvariable=self.selected_topic, width=55)
        self.topic_combo.grid(row=1, column=1, sticky="w", padx=6, pady=8)

        start_btn = ttk.Button(self, text="Start Quiz", command=self.start_quiz)
        start_btn.pack(pady=12)

        note = ttk.Label(
            self,
            text="Teacher note: edit questions.csv to add/replace questions. Answers must be A/B/C/D.",
            font=("Segoe UI", 10)
        )
        note.pack(pady=10)

    def _build_quiz_screen(self):
        self._clear()

        top = ttk.Frame(self)
        top.pack(fill="x", padx=18, pady=12)

        self.progress_label = ttk.Label(top, text="", font=("Segoe UI", 11, "bold"))
        self.progress_label.pack(side="left")

        quit_btn = ttk.Button(top, text="End Quiz", command=self.end_quiz_early)
        quit_btn.pack(side="right")

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=18, pady=10)

        self.question_label = ttk.Label(body, text="", font=("Segoe UI", 14, "bold"), wraplength=800, justify="left")
        self.question_label.pack(anchor="w", pady=10)

        self.topic_label = ttk.Label(body, text="", font=("Segoe UI", 10), wraplength=800, justify="left")
        self.topic_label.pack(anchor="w", pady=2)

        self.option_buttons: List[ttk.Radiobutton] = []
        for i in range(4):
            rb = ttk.Radiobutton(body, text="", variable=self.selected_option, value=i)
            rb.pack(anchor="w", pady=6)
            self.option_buttons.append(rb)

        bottom = ttk.Frame(self)
        bottom.pack(fill="x", padx=18, pady=14)

        self.feedback_label = ttk.Label(bottom, text="", font=("Segoe UI", 10))
        self.feedback_label.pack(side="left")

        self.submit_btn = ttk.Button(bottom, text="Submit", command=self.submit_answer)
        self.submit_btn.pack(side="right")

        self._show_next_question()

    def _build_results_screen(self):
        self._clear()

        header = ttk.Label(self, text="Results", font=("Segoe UI", 18, "bold"))
        header.pack(pady=18)

        percent = (self.correct / self.total_initial * 100) if self.total_initial else 0.0

        summary = (
            f"Unit: {self.selected_unit.get()}\n"
            f"Topic: {self.selected_topic.get()}\n\n"
            f"Score: {self.correct} / {self.total_initial}\n"
            f"Percentage: {percent:.1f}%"
        )

        label = ttk.Label(self, text=summary, font=("Segoe UI", 12), justify="left")
        label.pack(pady=12)

        btns = ttk.Frame(self)
        btns.pack(pady=18)

        ttk.Button(btns, text="Restart", command=self._build_start_screen).grid(row=0, column=0, padx=8)
        ttk.Button(btns, text="Close", command=self.destroy).grid(row=0, column=1, padx=8)

    def _on_unit_change(self, _event=None):
        unit = self.selected_unit.get().strip()
        topics = ["All topics"]
        unit_qs = [q for q in self.all_questions if q.unit == unit]
        if unit_qs:
            topics += sorted({q.topic for q in unit_qs if q.topic})
        self.selected_topic.set("All topics")
        self.topic_combo.configure(values=topics)

    def start_quiz(self):
        unit = self.selected_unit.get().strip()
        if not unit:
            messagebox.showwarning("Choose a unit", "Please select a unit to revise.")
            return

        topic = self.selected_topic.get().strip()

        bank = [q for q in self.all_questions if q.unit == unit]
        if topic and topic != "All topics":
            bank = [q for q in bank if q.topic == topic]

        if not bank:
            messagebox.showwarning("No questions", "No questions found for that selection.")
            return

        self.queue = [
            Question(unit=q.unit, topic=q.topic, prompt=q.prompt, options=list(q.options), answer_index=q.answer_index)
            for q in bank
        ]
        random.shuffle(self.queue)

        self.total_initial = len(self.queue)
        self.correct = 0
        self.attempted_first_time = 0
        self.current = None
        self.selected_option.set(-1)

        self._build_quiz_screen()

    def _show_next_question(self):
        if not self.queue:
            self._build_results_screen()
            return

        self.current = self.queue.pop(0)
        self.selected_option.set(-1)
        self.feedback_label.config(text="")

        self.progress_label.config(
            text=f"Question {min(self.attempted_first_time + 1, self.total_initial)} of {self.total_initial}"
        )

        self.question_label.config(text=self.current.prompt)
        self.topic_label.config(text=f"Topic: {self.current.topic}")

        for i, rb in enumerate(self.option_buttons):
            rb.config(text=f"{chr(65+i)}. {self.current.options[i]}")

    def submit_answer(self):
        if not self.current:
            return

        choice = self.selected_option.get()
        if choice not in [0, 1, 2, 3]:
            messagebox.showinfo("Choose an answer", "Please select an option before submitting.")
            return

        if self.current.asked_count == 0:
            self.attempted_first_time += 1
        self.current.asked_count += 1

        if choice == self.current.answer_index:
            self.correct += 1
            self.feedback_label.config(text="✅ Correct!")
        else:
            correct_text = self.current.options[self.current.answer_index]
            self.feedback_label.config(text=f"❌ Not quite. Correct answer: {correct_text}")

            if self.current.asked_count == 1:
                self.queue.append(self.current)

        self.after(650, self._show_next_question)

    def end_quiz_early(self):
        if messagebox.askyesno("End quiz?", "Are you sure you want to end the quiz now?"):
            self._build_results_screen()


if __name__ == "__main__":
    app = RetrievalQuizApp(csv_path="questions.csv")
    app.mainloop()
