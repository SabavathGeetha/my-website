from flask import Flask, render_template, request, redirect, session, send_file
import os
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
import boto3

app = Flask(__name__)
app.secret_key = 'secret123'

UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# AWS S3 config (replace with your keys)
s3 = boto3.client(
    's3',
    aws_access_key_id='YOUR_KEY',
    aws_secret_access_key='YOUR_SECRET'
)
BUCKET_NAME = 'your-bucket-name'

users = {}  # simple in-memory user storage


# 🔐 Encryption function
def encrypt_file(data):
    key = get_random_bytes(16)
    cipher = AES.new(key, AES.MODE_EAX)
    ciphertext, tag = cipher.encrypt_and_digest(data)
    return key, cipher.nonce, ciphertext


# 🔓 Decryption function
def decrypt_file(key, nonce, ciphertext):
    cipher = AES.new(key, AES.MODE_EAX, nonce=nonce)
    return cipher.decrypt(ciphertext)


# 🏠 Home/Login
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = request.form['username']
        pwd = request.form['password']

        if user in users and users[user] == pwd:
            session['user'] = user
            return redirect('/dashboard')
        else:
            return "Invalid Credentials"
    return render_template('login.html')


# 📝 Register
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        users[request.form['username']] = request.form['password']
        return redirect('/')
    return render_template('register.html')


# 📊 Dashboard
@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    if 'user' not in session:
        return redirect('/')

    if request.method == 'POST':
        file = request.files['file']
        data = file.read()

        key, nonce, encrypted = encrypt_file(data)

        # Hybrid logic
        if len(data) < 5000000:  # <5MB → private cloud
            filepath = os.path.join(UPLOAD_FOLDER, file.filename)
            with open(filepath, 'wb') as f:
                f.write(encrypted)

            # save key info
            with open(filepath + ".key", 'wb') as f:
                f.write(key + nonce)

            return "Stored in Private Cloud"

        else:  # → public cloud (S3)
            temp_file = "temp.enc"
            with open(temp_file, 'wb') as f:
                f.write(encrypted)

            s3.upload_file(temp_file, BUCKET_NAME, file.filename)
            return "Stored in Public Cloud (S3)"

    return render_template('dashboard.html')


# 📥 Download
@app.route('/download/<filename>')
def download(filename):
    filepath = os.path.join(UPLOAD_FOLDER, filename)

    with open(filepath, 'rb') as f:
        encrypted = f.read()

    with open(filepath + ".key", 'rb') as f:
        key_nonce = f.read()

    key = key_nonce[:16]
    nonce = key_nonce[16:]

    decrypted = decrypt_file(key, nonce, encrypted)

    temp = "decrypted_" + filename
    with open(temp, 'wb') as f:
        f.write(decrypted)

    return send_file(temp, as_attachment=True)


# 🚪 Logout
@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect('/')


if __name__ == '__main__':
    app.run(debug=True)