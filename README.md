# Face Recognition Attendance

A Flask web application for managing students and recording attendance with face recognition.

## Features

- Admin login and dashboard
- Student create, edit, and delete workflows
- Webcam-based face capture
- OpenCV LBPH model training
- Face-recognition attendance recording
- Daily attendance reports

## Requirements

- Python 3.10 or newer
- MySQL Server
- A working webcam for face capture and recognition

Install the Python dependencies in a virtual environment:

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
python -m pip install flask mysql-connector-python opencv-contrib-python numpy
```

## Database & Environment Setup

1. Create the MySQL database and tables using the included [`schema.sql`](schema.sql):

   ```powershell
   mysql -u root -p < schema.sql
   ```

2. Configure environment variables (see [`.env.example`](.env.example)):

   ```powershell
   $env:SECRET_KEY="your-random-secret"
   $env:MYSQL_HOST="localhost"
   $env:MYSQL_USER="root"
   $env:MYSQL_PASSWORD="your-mysql-password"
   $env:MYSQL_DATABASE="face_attendance"
   ```

## Run

From the project directory:

```powershell
venv\Scripts\Activate.ps1
python app.py
```

Then open `http://127.0.0.1:5000` in a browser.

Enroll a student, capture face images, train the model, and use the attendance scanner. Captured images and attendance exports are kept locally and are excluded from Git by `.gitignore`.

## Project Structure

```text
app.py                         Flask application
templates/                     HTML pages
static/                        CSS, JavaScript, and image assets
haarcascade_frontalface_default.xml
                               OpenCV face detector
trainer.yml                    Trained LBPH face-recognition model
```