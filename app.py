import os
import csv
import io
import uuid
from flask import Flask, render_template, request, redirect, url_for, session, flash
from statistics import mean

app = Flask(__name__)
# dev secret; replace for production
app.secret_key = os.environ.get("FLASK_SECRET", "dev-secret-key")

DATA_STORE = {}

def parse_csv(file_storage):
    """
    Expect CSV columns: Name, Subject, Marks (case-insensitive)
    Returns a dict with computed summaries and lists ready for templates.
    """
    raw = file_storage.read().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(raw))

    if not reader.fieldnames:
        raise ValueError("CSV appears empty or malformed.")

    # normalize header names to lowercase
    headers = [h.strip().lower() for h in reader.fieldnames]
    required = {"name", "subject", "marks"}
    if not required.issubset(set(headers)):
        raise ValueError("CSV must contain columns: Name, Subject, Marks (case-insensitive).")

    records = []
    subject_lists = {}
    marks_list = []

    for row in reader:
        # normalize keys from the row
        row_norm = {k.strip().lower(): (v.strip() if v is not None else "") for k, v in row.items()}
        name = row_norm.get("name", "")
        subject = row_norm.get("subject", "")
        marks_raw = row_norm.get("marks", "")
        if marks_raw == "":
            continue
        try:
            marks = float(marks_raw)
        except ValueError:
            # skip rows with invalid marks
            continue

        records.append({"name": name, "subject": subject, "marks": marks})
        subject_lists.setdefault(subject, []).append(marks)
        marks_list.append(marks)

    if not records:
        raise ValueError("No valid rows found in CSV (check marks or headers).")

    overall_avg = round(sum(marks_list) / len(marks_list), 2)
    max_mark = max(marks_list)
    min_mark = min(marks_list)
    max_students = [r["name"] for r in records if r["marks"] == max_mark]
    min_students = [r["name"] for r in records if r["marks"] == min_mark]

    subject_avgs = {sub: round(sum(lst) / len(lst), 2) for sub, lst in subject_lists.items()}

    def grade_label(m):
        if m >= 90:
            return "A"
        if m >= 80:
            return "B"
        if m >= 70:
            return "C"
        if m >= 60:
            return "D"
        return "F"

    grade_counts = {"A": 0, "B": 0, "C": 0, "D": 0, "F": 0}
    for m in marks_list:
        grade_counts[grade_label(m)] += 1

    return {
        "records": records,
        "overall_avg": overall_avg,
        "max_mark": max_mark,
        "max_students": max_students,
        "min_mark": min_mark,
        "min_students": min_students,
        "subject_avgs": subject_avgs,
        "grade_counts": grade_counts,
    }


@app.route("/", methods=["GET", "POST"])
def summary():
    if request.method == "POST":
        if "file" not in request.files:
            flash("No file part in the request.", "danger")
            return redirect(url_for("summary"))
        file = request.files["file"]
        if file.filename == "":
            flash("Please choose a CSV file to upload.", "danger")
            return redirect(url_for("summary"))
        if not file.filename.lower().endswith(".csv"):
            flash("Only .csv files are accepted.", "danger")
            return redirect(url_for("summary"))

        try:
            processed = parse_csv(file)
        except Exception as e:
            flash(str(e), "danger")
            return redirect(url_for("summary"))

        upload_id = uuid.uuid4().hex
        DATA_STORE[upload_id] = processed
        session["upload_id"] = upload_id
        flash("File processed successfully.", "success")
        return redirect(url_for("summary"))

    # GET request
    data = None
    upload_id = session.get("upload_id")
    if upload_id:
        data = DATA_STORE.get(upload_id)
    return render_template("summary.html", data=data)


@app.route("/analytics")
def analytics():
    upload_id = session.get("upload_id")
    if not upload_id or upload_id not in DATA_STORE:
        flash("Please upload a CSV first (use the Summary page).", "warning")
        return redirect(url_for("summary"))
    data = DATA_STORE[upload_id]
    
    subjects = list(data["subject_avgs"].keys())
    subject_avgs = list(data["subject_avgs"].values())
    grades = list(data["grade_counts"].keys())
    grade_counts = list(data["grade_counts"].values())
    return render_template(
        "analytics.html",
        subjects=subjects,
        subject_avgs=subject_avgs,
        grades=grades,
        grade_counts=grade_counts,
        subject_pairs=zip(subjects, subject_avgs),
    )


if __name__ == "__main__":
    # run dev server
    app.run(host="0.0.0.0", port=5000, debug=True)
