from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, session, Response, abort
import mysql.connector
import cv2
import os
import urllib.request
import numpy as np

# Download the AI file automatically if it's missing!
cascade_url = 'https://raw.githubusercontent.com/opencv/opencv/master/data/haarcascades/haarcascade_frontalface_default.xml'
cascade_path = 'haarcascade_frontalface_default.xml'
if not os.path.exists(cascade_path):
    print("Downloading Haar Cascade AI file from GitHub...")
    urllib.request.urlretrieve(cascade_url, cascade_path)

if not os.path.exists('face_data'):
    os.makedirs('face_data')

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY') or os.urandom(24)

# Database configuration (loaded from environment variables)
db_config = {
    'host': os.getenv('MYSQL_HOST', 'localhost'),
    'user': os.getenv('MYSQL_USER', 'root'),
    'password': os.getenv('MYSQL_PASSWORD', ''),
    'database': os.getenv('MYSQL_DATABASE', 'face_attendance')
}

def get_db_connection():
    return mysql.connector.connect(**db_config)

# --- ROUTES ---

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM admins WHERE username = %s AND password = %s", (username, password))
        admin = cursor.fetchone()
        cursor.close()
        conn.close()

        if admin:
            session['loggedin'] = True
            session['username'] = admin['username']
            return redirect(url_for('dashboard'))
        else:
            flash('Incorrect username or password!')
            return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'loggedin' not in session: return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM students")
    total_students = cursor.fetchone()[0]
    
    today_date = datetime.now().strftime("%Y-%m-%d")
    cursor.execute("SELECT COUNT(*) FROM attendance WHERE date = %s", (today_date,))
    present_today = cursor.fetchone()[0]
    
    cursor.close()
    conn.close()
    
    attendance_percentage = round((present_today / total_students) * 100) if total_students > 0 else 0
        
    return render_template('dashboard.html', total_students=total_students, present_today=present_today, attendance_percentage=attendance_percentage)

@app.route('/students')
def view_students():
    if 'loggedin' not in session: return redirect(url_for('login'))
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM students ORDER BY created_at DESC")
    all_students = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('students.html', students=all_students)

@app.route('/add_student', methods=['GET', 'POST'])
def add_student():
    if 'loggedin' not in session: return redirect(url_for('login'))
    if request.method == 'POST':
        roll_number, name = request.form['roll_number'], request.form['name']
        department, semester = request.form['department'], request.form['semester']
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO students (roll_number, name, department, semester) VALUES (%s, %s, %s, %s)", 
                           (roll_number, name, department, semester))
            conn.commit()
            student_id = cursor.lastrowid
            flash('Student Profile Created! Initializing camera...')
            return redirect(url_for('capture_face', student_id=student_id))
        except Exception as e:
            flash(f"Error: Could not add student. ({e})")
        finally:
            cursor.close()
            conn.close()
    return render_template('add_student.html')

@app.route('/delete_student/<int:id>', methods=['POST'])
def delete_student(id):
    if 'loggedin' not in session: return redirect(url_for('login'))
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM students WHERE student_id = %s", (id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Student deleted successfully!')
    return redirect(url_for('view_students'))

@app.route('/edit_student/<int:id>', methods=['GET', 'POST'])
def edit_student(id):
    if 'loggedin' not in session: return redirect(url_for('login'))
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    if request.method == 'POST':
        cursor.execute("UPDATE students SET roll_number = %s, name = %s, department = %s, semester = %s WHERE student_id = %s", 
                       (request.form['roll_number'], request.form['name'], request.form['department'], request.form['semester'], id))
        conn.commit()
        cursor.close()
        conn.close()
        flash('Student updated successfully!')
        return redirect(url_for('view_students'))
    cursor.execute("SELECT * FROM students WHERE student_id = %s", (id,))
    student = cursor.fetchone()
    cursor.close()
    conn.close()
    return render_template('edit_student.html', student=student)

@app.route('/reports')
def reports():
    if 'loggedin' not in session: return redirect(url_for('login'))
    today_date = datetime.now().strftime("%Y-%m-%d")
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT s.roll_number, s.name, s.department, a.time, a.status 
        FROM attendance a JOIN students s ON a.student_id = s.student_id
        WHERE a.date = %s ORDER BY a.time DESC
    """, (today_date,))
    attendance_records = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('reports.html', records=attendance_records, date=today_date)

# --- AI TRAINING ---
@app.route('/train_model')
def train_model():
    if 'loggedin' not in session: return redirect(url_for('login'))
    data_path = 'face_data'
    image_paths = [os.path.join(data_path, f) for f in os.listdir(data_path) if f.endswith('.jpg')]
    if not image_paths:
        flash("No face data found! Please enroll a student first.")
        return redirect(url_for('dashboard'))
    faces, ids = [], []
    for image_path in image_paths:
        parts = os.path.basename(image_path).split("_")
        if len(parts) < 3 or not parts[1].isdigit():
            continue
        img_numpy = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
        if img_numpy is None:
            continue
        faces.append(img_numpy)
        ids.append(int(parts[1]))
    if not faces:
        flash("No valid training images found! Please capture student face images first.")
        return redirect(url_for('dashboard'))
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.train(faces, np.array(ids))
    recognizer.write('trainer.yml')
    flash("AI Model Trained Successfully! Ready for attendance.")
    return redirect(url_for('dashboard'))

# --- WEBCAM ROUTES ---
@app.route('/capture_face/<int:student_id>')
def capture_face(student_id):
    if 'loggedin' not in session: return redirect(url_for('login'))
    return render_template('capture.html', student_id=student_id)

def generate_frames(student_id):
    camera = cv2.VideoCapture(0)
    if not camera.isOpened():
        return
    face_classifier = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')
    count = 0
    try:
        while True:
            success, frame = camera.read()
            if not success:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_classifier.detectMultiScale(gray, 1.3, 5)
            for (x, y, w, h) in faces:
                count += 1
                cv2.imwrite(f"face_data/student_{student_id}_{count}.jpg", gray[y:y+h, x:x+w])
                cv2.rectangle(frame, (x, y), (x+w, y+h), (255, 0, 0), 2)
                cv2.putText(frame, f"Capturing Face: {count}/50", (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
            ret, buffer = cv2.imencode('.jpg', frame)
            if not ret:
                continue
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
            if count >= 50:
                break
    finally:
        camera.release()

@app.route('/video_feed/<int:student_id>')
def video_feed(student_id):
    if 'loggedin' not in session:
        abort(401)
    return Response(generate_frames(student_id), mimetype='multipart/x-mixed-replace; boundary=frame')

# --- AR SCANNER ---
def overlay_transparent(bg, overlay, x, y):
    bg_h, bg_w = bg.shape[0], bg.shape[1]
    h, w = overlay.shape[0], overlay.shape[1]
    if x >= bg_w or y >= bg_h: return bg
    if x + w > bg_w: w = bg_w - x; overlay = overlay[:, :w]
    if y + h > bg_h: h = bg_h - y; overlay = overlay[:h]
    if overlay.shape[2] < 4:
        bg[y:y+h, x:x+w] = overlay
        return bg
    mask = overlay[..., 3:] / 255.0
    bg[y:y+h, x:x+w] = (1.0 - mask) * bg[y:y+h, x:x+w] + mask * overlay[..., :3]
    return bg

@app.route('/attendance')
def attendance():
    if 'loggedin' not in session: return redirect(url_for('login'))
    return render_template('attendance.html')

def generate_ar_frames():
    if not os.path.exists('trainer.yml'):
        return
    camera = cv2.VideoCapture(0)
    if not camera.isOpened():
        return
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read('trainer.yml')
    face_classifier = cv2.CascadeClassifier('haarcascade_frontalface_default.xml')
    spider_mask = cv2.imread('static/spiderman.png', cv2.IMREAD_UNCHANGED)
    villain_mask = cv2.imread('static/villain.png', cv2.IMREAD_UNCHANGED)
    marked_today = {}
    
    try:
        while True:
            success, frame = camera.read()
            if not success:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_classifier.detectMultiScale(gray, 1.3, 5)
            
            for (x, y, w, h) in faces:
                student_id, confidence = recognizer.predict(gray[y:y+h, x:x+w])
                
                if confidence < 75:  # STRICTNESS SETTING
                    if spider_mask is not None:
                        frame = overlay_transparent(frame, cv2.resize(spider_mask, (w, h)), x, y)
                    cv2.putText(frame, "HERO STUDENT", (x, y+h+25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
                    
                    today_date = datetime.now().strftime("%Y-%m-%d")
                    if marked_today.get(student_id) != today_date:
                        try:
                            conn = get_db_connection()
                            cursor = conn.cursor()
                            cursor.execute("SELECT * FROM attendance WHERE student_id = %s AND date = %s", (student_id, today_date))
                            if not cursor.fetchone():
                                cursor.execute("INSERT INTO attendance (student_id, date, time, status) VALUES (%s, %s, %s, 'Present')", 
                                               (student_id, today_date, datetime.now().strftime("%H:%M:%S")))
                                conn.commit()
                            marked_today[student_id] = today_date
                            cursor.close()
                            conn.close()
                        except Exception:
                            pass
                else:
                    if villain_mask is not None:
                        frame = overlay_transparent(frame, cv2.resize(villain_mask, (w, h)), x, y)
                    cv2.putText(frame, "VILLAIN DETECTED", (x, y+h+25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                    
            ret, buffer = cv2.imencode('.jpg', frame)
            if not ret:
                continue
            yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
    finally:
        camera.release()

@app.route('/ar_video_feed')
def ar_video_feed():
    if 'loggedin' not in session:
        abort(401)
    return Response(generate_ar_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

if __name__ == '__main__':
    app.run(debug=os.getenv('FLASK_DEBUG', 'false').lower() == 'true')