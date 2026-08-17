from flask import Flask
from flask_bcrypt import Bcrypt

# --- SETUP ---
app = Flask(__name__)
bcrypt = Bcrypt(app)

# --- CONFIGURATION: Define your users here ---
# Format: (Username, Password you want, Role)
users_to_create = [
    ("devAdmin",   "admin123",   "admin"),
    ("OfficerRoy", "officer123", "officer"),
    ("JohnDoe",    "user123",    "user")
]

print("\n" + "="*80)
print("COPY AND RUN THE FOLLOWING SQL COMMANDS IN YOUR DATABASE:")
print("="*80 + "\n")

# --- GENERATION LOGIC ---
for username, raw_password, role in users_to_create:
    # 1. Generate Hash
    pw_hash = bcrypt.generate_password_hash(raw_password).decode('utf-8')
    
    # 2. Generate SQL Statement
    # We insert directly into 'loginuser' with the correct role
    sql_statement = (
        f"INSERT INTO loginuser (username, password, role) "
        f"VALUES ('{username}', '{pw_hash}', '{role}');"
    )
    
    print(f"-- User: {username} | Password: {raw_password}")
    print(sql_statement)
    print("-" * 50)

print("\n" + "="*80)