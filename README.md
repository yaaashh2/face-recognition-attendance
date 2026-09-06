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

## Database Setup

Create a MySQL database named `face_attendance` and configure the `admins`, `students`, and `attendance` tables expected by `app.py`.

Update the database connection settings in `app.py` for the local MySQL username, password, and database. For production use, move these values to environment variables instead of committing credentials.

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