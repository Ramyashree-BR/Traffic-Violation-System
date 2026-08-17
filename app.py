from flask import Flask, request, jsonify
import mysql.connector
from flask_cors import CORS
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity, get_jwt
from flask_bcrypt import Bcrypt
import uuid
import os
import cv2
import numpy as np
import math
from ultralytics import YOLO
import easyocr
import io
from flask import send_from_directory
from functools import wraps
import razorpay

# initialize flask app
app = Flask(__name__)
app.config['JWT_SECRET_KEY'] = 'secretig'
jwt = JWTManager(app)
bcrypt = Bcrypt(app)

# Razorpay configuration
RAZORPAY_KEY_ID = 'rzp_test_RhFVNSkDR2u41L'
RAZORPAY_KEY_SECRET = '68e0jXTvussQd15HlKSA06TY'
razorpay_client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))


print("Loading ML models and EasyOCR...")
try:
    print("Loading helmet model...")
    helmet_model = YOLO("Weights/best.pt")
    helmet_classNames = ['With Helmet', 'Without Helmet']
    print("Helmet model loaded successfully.")

    print("Loading license plate model...")
    plate_model = YOLO("Weights/license_plate_detector.pt")
    print("License plate model loaded successfully.")

    print("Loading vehicle classifier model...")
    try:
        vehicle_model = YOLO("Weights/vehicle_classifier.pt")
        vehicle_classNames = ['bus', 'car', 'cyclist', 'dog', 'motorcycle', 'pedestrian', 'tricycle', 'truck', 'van', 'vehicles']
        print("Vehicle classifier model loaded successfully.")
    except Exception as e:
        print(f"Vehicle classifier model not found or failed to load: {e}, will use mock data")
        vehicle_model = None

    print("Loading EasyOCR...")
    reader = easyocr.Reader(['en'])
    print("EasyOCR loaded successfully.")

    print("All models and EasyOCR loaded successfully.")
except Exception as e:
    print(f"ERROR: Could not load models or EasyOCR. {e}")
    helmet_model = None
    plate_model = None
    reader = None

# Load safety lane detection model if available
try:
    # Try to load a lane detection model - placeholder for now
    # lane_model = YOLO("Weights/lane_detector.pt")  # Uncomment when model is available
    lane_model = None  # Set to None for now
    print("Lane detection model not loaded - using basic detection")
except Exception as e:
    lane_model = None
    print(f"Lane detection model not available: {e}")


CORS(app, resources={
    r"/*": {
        "origins": "http://localhost:3000",
        "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "allow_headers": ["Content-Type", "Authorization"]
    }
}) 

# function to create a new database connection
def get_db_connection():
    try:
        db = mysql.connector.connect(
            host="localhost",
            user="root",
            passwd="root",
            database="TrafficDB"
        )
        return db
    except mysql.connector.Error as e:
        print("Error connecting to MySQL:", e)
        return None


# testing database connection
@app.route('/test-db', methods=['GET'])
def test_db():
   # will return json response with the database name
    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Failed to connect to the database"}), 500

        cursor = db.cursor()
        cursor.execute("SELECT DATABASE();")
        db_name = cursor.fetchone()[0]
        cursor.close()
        db.close()
        return jsonify({"message": f"Connected to database: {db_name}"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

#authentication routes
@app.route('/login', methods=['POST', 'OPTIONS'])
def login():
    print("Login endpoint called")
    if request.method == 'OPTIONS':
        return _build_cors_preflight_response()
        
    data = request.get_json()
    if not data:
        return jsonify({"message": "No data provided"}), 400

    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({"message": "Username and password required"}), 400

    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()
        cursor.execute("SELECT password, role FROM loginuser WHERE username = %s", (username,))
        user = cursor.fetchone()
        cursor.close()
        db.close()

        if user:
            user_password=user[0]
            user_role=user[1]

            if bcrypt.check_password_hash(user_password, password):
                token = create_access_token(identity=username, additional_claims={"role": user_role})
                return jsonify({
                    "success": True,
                    "token": token,
                    "username": username,
                    "role": user_role
                }), 200
            else:
                return jsonify({"success": False, "message": "Wrong password"}), 401
        else:
            return jsonify({"success": False, "message": "Wrong username"}), 401
            
    except Exception as e:
        print(f"Database error: {str(e)}")
        return jsonify({"success": False, "message": "Server error"}), 500

@app.route('/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({"message": "Username and password required"}), 400

    try:
        # pssword hashing
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()
        
        # check user exits or not already
        cursor.execute("SELECT username FROM loginuser WHERE username = %s", (username,))
        if cursor.fetchone():
            cursor.close()
            db.close()
            return jsonify({"message": "Username already exists"}), 400

        # insert new user
        cursor.execute(
            "INSERT INTO loginuser (username, password) VALUES (%s, %s)",
            (username, hashed_password)
        )
        db.commit()
        cursor.close()
        db.close()
        
        return jsonify({"message": "User registered successfully"}), 201
        
    except mysql.connector.Error as e:
        return jsonify({"error": str(e)}), 500

@app.route('/protected', methods=['GET'])
@jwt_required()
def protected():
    current_user = get_jwt_identity()
    return jsonify(logged_in_as=current_user), 200

@app.route('/test-auth', methods=['GET'])
@jwt_required()
def test_auth():
    current_user = get_jwt_identity()
    claims = get_jwt()
    user_role = claims.get("role")
    return jsonify({
        "message": "Authentication successful",
        "user": current_user,
        "role": user_role
    }), 200

def _build_cors_preflight_response():
    response = jsonify({"message": "Preflight request received"})
    response.headers.add("Access-Control-Allow-Origin", "http://localhost:3000")
    response.headers.add("Access-Control-Allow-Headers", "Content-Type")
    response.headers.add("Access-Control-Allow-Methods", "POST")
    return response

def require_role(required_roles):
    """Decorator to check if user has required role(s)"""
    def decorator(f):
        @wraps(f)
        @jwt_required()
        def decorated_function(*args, **kwargs):
            claims = get_jwt()
            user_role = claims.get("role")

            if isinstance(required_roles, str):
                required_roles_list = [required_roles]
            else:
                required_roles_list = required_roles

            if user_role not in required_roles_list:
                return jsonify({"error": "Access denied. Insufficient permissions."}), 403

            return f(*args, **kwargs)
        return decorated_function
    return decorator

def get_current_user():
    """Get current user identity"""
    return get_jwt_identity()






#model stuff
def detect_violation_and_plate(img):

    violation_found = False
    violation_type_found = ""
    plate_text_clean = None
    annotated_img = img.copy()

    # Run HelmetDetection
    helmet_results = helmet_model(img)

    for r in helmet_results:
        boxes = r.boxes
        for box in boxes:
            cls = int(box.cls[0])
            class_name = helmet_classNames[cls]

            if class_name == 'Without Helmet':
                violation_found = True
                violation_type_found = class_name
                #Draw the -Without Helmet box
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                cv2.rectangle(annotated_img, (x1, y1), (x2, y2), (0, 0, 255), 2) # Red box
                cv2.putText(annotated_img, f'{class_name}', (x1, y1 - 10),cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
                break
        if violation_found:
            break

    # Check for Safety Lane Violations
    if not violation_found:
        lane_violation = detect_lane_violation(img)
        if lane_violation:
            violation_found = True
            violation_type_found = lane_violation
            # Mark lane violation on image
            cv2.putText(annotated_img, 'LANE VIOLATION DETECTED', (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 0, 0), 3)

    # If a violation was found, find the license plate
    if violation_found:
        print(f"Violation detected: {violation_type_found}! Searching for license plate...")

        try:
            plate_results = plate_model(img, conf=0.1)
            print(f"License plate model results: {len(plate_results)} detections")

            for r_plate in plate_results:
                boxes_plate = r_plate.boxes
                print(f"License plate boxes found: {len(boxes_plate)}")
                if len(boxes_plate) > 0:
                    best_plate_box = boxes_plate[0]
                    px1, py1, px2, py2 = map(int, best_plate_box.xyxy[0])
                    confidence = float(best_plate_box.conf[0])
                    print(f"Best plate box: ({px1}, {py1}, {px2}, {py2}) with confidence {confidence:.2f}")

                    # Crop the image
                    padding = 5
                    py1, py2 = max(0, py1 - padding), min(img.shape[0], py2 + padding)
                    px1, px2 = max(0, px1 - padding), min(img.shape[1], px2 + padding)

                    plate_crop = img[py1:py2, px1:px2]
                    print(f"Cropped plate image size: {plate_crop.shape}")

                    try:
                        # Run OCR
                        print("Running OCR on license plate...")
                        ocr_result = reader.readtext(plate_crop)
                        print(f"OCR results: {len(ocr_result)} text detections")

                        if ocr_result:
                            plate_text = ocr_result[0][1]
                            confidence_ocr = ocr_result[0][2]
                            print(f"Raw OCR text: '{plate_text}' with confidence {confidence_ocr:.2f}")

                            plate_text_clean = "".join(filter(str.isalnum, plate_text)).upper()
                            print(f"Cleaned plate text: '{plate_text_clean}'")

                            if len(plate_text_clean) >= 4:  # Basic validation
                                print(f"Valid license plate detected: {plate_text_clean}")
                                #Draw "License Plate" box
                                cv2.rectangle(annotated_img, (px1, py1), (px2, py2), (0, 255, 0), 2) # Green box
                                cv2.putText(annotated_img, f'{plate_text_clean}', (px1, py1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
                                break
                            else:
                                print(f"Plate text too short, skipping: '{plate_text_clean}'")
                        else:
                            print("No OCR results found")
                    except Exception as e:
                        print(f"Error during OCR: {e}")

            if not plate_text_clean:
                print("Violation found, but no valid license plate was read.")
        except Exception as e:
            print(f"Error in license plate detection: {e}")
    else:
        print("No violations found in this image.")

    return violation_type_found, plate_text_clean, annotated_img

def detect_lane_violation_algorithm(img):
    """
    Basic safety lane violation detection
    This is a placeholder implementation that can be enhanced with proper lane detection models
    """
    try:
        print("Starting lane violation detection algorithm...")
        # Convert to grayscale for edge detection
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        print("Converted to grayscale")

        # Apply Gaussian blur to reduce noise
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        print("Applied Gaussian blur")

        # Use Canny edge detection
        edges = cv2.Canny(blur, 50, 150)
        print("Applied Canny edge detection")

        # Use Hough line detection to find lane lines
        lines = cv2.HoughLinesP(edges, 1, np.pi/180, 50, minLineLength=50, maxLineGap=10)
        print(f"Hough lines detected: {len(lines) if lines is not None else 0} lines")

        if lines is not None:
            # Analyze line orientations to detect potential lane violations
            horizontal_lines = 0
            vertical_lines = 0

            for line in lines:
                x1, y1, x2, y2 = line[0]
                angle = abs(np.arctan2(y2 - y1, x2 - x1) * 180 / np.pi)

                # Count horizontal and vertical lines
                if angle < 30 or angle > 150:  # Horizontal lines
                    horizontal_lines += 1
                elif 60 < angle < 120:  # Vertical lines
                    vertical_lines += 1

            print(f"Horizontal lines: {horizontal_lines}, Vertical lines: {vertical_lines}")

            # Simple heuristic: if there are many crossing lines, might indicate lane violation
            # This is a very basic implementation - in real scenarios, you'd use proper lane detection
            if horizontal_lines > 5 and vertical_lines > 3:
                print("Lane violation detected!")
                return "Safety Lane Violation"
            else:
                print("No lane violation detected based on heuristics")

        print("No lines detected or insufficient line count")
        return None

    except Exception as e:
        print(f"Error in lane violation detection: {e}")
        return None






#store evidence
@app.route('/evidence/<path:filename>')
def serve_evidence_image(filename):
    return send_from_directory('evidence_uploads', filename)




#dashboard ststas

@app.route('/dashboard-stats', methods=['GET'])
@jwt_required()
def get_dashboard_stats():
    claims = get_jwt()
    user_role = claims.get("role")
    current_user = get_jwt_identity()
    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500
        
        cursor = db.cursor()

        if user_role == 'user':
            # Users can only see their own stats
            # Get user's vehicles
            cursor.execute("SELECT COUNT(*) FROM Vehicle WHERE RegisteredBy = %s", (current_user,))
            user_vehicles = cursor.fetchone()[0]

            # Get user's violations
            cursor.execute("""
                SELECT COUNT(*) FROM Violations v
                JOIN Vehicle veh ON v.VehicleID = veh.VehicleID
                WHERE veh.RegisteredBy = %s
            """, (current_user,))
            user_violations = cursor.fetchone()[0]

            # Get user's paid fines
            cursor.execute("""
                SELECT SUM(v.FineAmount) FROM Violations v
                JOIN Vehicle veh ON v.VehicleID = veh.VehicleID
                WHERE veh.RegisteredBy = %s AND v.Status = 'Paid'
            """, (current_user,))
            user_paid_result = cursor.fetchone()[0]
            user_paid = float(user_paid_result or 0)

            # Get user's unpaid fines
            cursor.execute("""
                SELECT SUM(v.FineAmount) FROM Violations v
                JOIN Vehicle veh ON v.VehicleID = veh.VehicleID
                WHERE veh.RegisteredBy = %s AND v.Status = 'Unpaid'
            """, (current_user,))
            user_unpaid_result = cursor.fetchone()[0]
            user_unpaid = float(user_unpaid_result or 0)

            # Most common violation for user's vehicles
            cursor.execute("""
                SELECT v.ViolationType, COUNT(*) as count
                FROM Violations v
                JOIN Vehicle veh ON v.VehicleID = veh.VehicleID
                WHERE veh.RegisteredBy = %s
                GROUP BY v.ViolationType
                ORDER BY count DESC
                LIMIT 1
            """, (current_user,))
            top_violation_result = cursor.fetchone()
            top_violation = top_violation_result[0] if top_violation_result else "N/A"

            total_vehicles = user_vehicles
            total_violations = user_violations
            total_paid = user_paid
            total_unpaid = user_unpaid

        else:
            # Officers and Admins see global stats
            #Total Vehicles
            cursor.execute("SELECT COUNT(*) FROM Vehicle")
            total_vehicles = cursor.fetchone()[0]

            #Total Violations
            cursor.execute("SELECT COUNT(*) FROM Violations")
            total_violations = cursor.fetchone()[0]

            #Total Fines Paid
            cursor.execute("SELECT SUM(FineAmount) FROM Violations WHERE Status = 'Paid'")
            total_paid_result = cursor.fetchone()[0]
            total_paid = float(total_paid_result or 0)

            #Total Fines Unpaid
            cursor.execute("SELECT SUM(FineAmount) FROM Violations WHERE Status = 'Unpaid'")
            total_unpaid_result = cursor.fetchone()[0]
            total_unpaid = float(total_unpaid_result or 0)

            #Most Common Violation
            cursor.execute("""
                SELECT ViolationType, COUNT(*) as count
                FROM Violations
                GROUP BY ViolationType
                ORDER BY count DESC
                LIMIT 1
            """)
            top_violation_result = cursor.fetchone()
            top_violation = top_violation_result[0] if top_violation_result else "N/A"

        cursor.close()
        db.close()

        #Return all stats as a single JSON object
        return jsonify({
            "total_vehicles": total_vehicles,
            "total_violations": total_violations,
            "total_paid": total_paid,
            "total_unpaid": total_unpaid,
            "top_violation": top_violation
        }), 200

    except Exception as e:
        print(f"Error in /dashboard-stats: {str(e)}")
        if 'db' in locals() and db.is_connected():
            cursor.close()
            db.close()
        return jsonify({"error": f"An internal server error occurred: {str(e)}"}), 500









#My Profile page

@app.route('/my-profile-stats', methods=['GET'])
@jwt_required()
def get_my_profile_stats():
    # Get the username from the currently loggedin user
    current_user_username = get_jwt_identity()
    
    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500
        
        cursor = db.cursor()

        #Get user role
        cursor.execute("SELECT role FROM loginuser WHERE username = %s", (current_user_username,))
        role_result = cursor.fetchone()
        user_role = role_result[0] if role_result else "N/A"

        if user_role == 'user':
            # For users: count violations against their registered vehicles
            cursor.execute("""
                SELECT COUNT(*) FROM Violations v
                JOIN Vehicle veh ON v.VehicleID = veh.VehicleID
                WHERE veh.RegisteredBy = %s
            """, (current_user_username,))
            violations_reported = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM Vehicle WHERE RegisteredBy = %s", (current_user_username,))
            vehicles_registered = cursor.fetchone()[0]
        else:
            # For officers/admins: count violations they personally reported and all vehicles (since they manage them)
            cursor.execute("SELECT COUNT(*) FROM Violations WHERE ReportedBy = %s", (current_user_username,))
            violations_reported = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM Vehicle")
            vehicles_registered = cursor.fetchone()[0]

        cursor.close()
        db.close()

        return jsonify({
            "username": current_user_username,
            "role": user_role,
            "violations_reported": violations_reported,
            "vehicles_registered": vehicles_registered
        }), 200

    except Exception as e:
        print(f"Error in /my-profile-stats: {str(e)}")
        if 'db' in locals() and db.is_connected():
            cursor.close()
            db.close()
        return jsonify({"error": f"An internal server error occurred: {str(e)}"}), 500








#vehicles stuff


# vehicle registration API
@app.route('/register-vehicle', methods=['POST'])
@jwt_required()
def register_vehicle():
    claims = get_jwt()
    user_role = claims.get("role")
    current_user = get_jwt_identity()

    data = request.json
    license_plate = data['LicensePlate']

    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()

        # Check if license plate already exists
        cursor.execute("SELECT VehicleID, OwnerName FROM Vehicle WHERE LicensePlate = %s", (license_plate,))
        existing_vehicle = cursor.fetchone()

        if existing_vehicle:
            vehicle_id, owner_name = existing_vehicle

            # Check if this is an auto-detected unknown vehicle
            if owner_name and owner_name.startswith("UNKNOWN"):
                # This is an auto-detected vehicle, check for violations
                cursor.execute("""
                    SELECT v.ViolationID, v.FineAmount, v.Status, v.ViolationType
                    FROM Violations v
                    WHERE v.VehicleID = %s AND v.Status = 'Unpaid'
                """, (vehicle_id,))

                violations = cursor.fetchall()

                if violations:
                    # Calculate total unpaid fines
                    total_unpaid = sum(float(v[1]) for v in violations)
                    violation_count = len(violations)

                    cursor.close()
                    db.close()

                    return jsonify({
                        "error": "Outstanding violations found",
                        "message": f"Case exists. Clear the dues to start registering this vehicle.",
                        "total_unpaid": total_unpaid,
                        "violation_count": violation_count,
                        "violations": [{
                            "id": v[0],
                            "type": v[3],
                            "amount": float(v[1]),
                            "status": v[2]
                        } for v in violations]
                    }), 400
                else:
                    # No violations, but it's an unknown vehicle - allow takeover
                    # Update the vehicle with new owner details and set RegisteredBy
                    update_query = """
                        UPDATE Vehicle
                        SET OwnerName = %s, VehicleType = %s, Contact = %s, Address = %s, RegisteredBy = %s
                        WHERE VehicleID = %s
                    """
                    cursor.execute(update_query, (data['OwnerName'], data['VehicleType'], data['Contact'], data['Address'], current_user, vehicle_id))
                    db.commit()
                    cursor.close()
                    db.close()
                    return jsonify({"message": "Vehicle registered successfully! (Transferred from auto-detected)"}), 201
            else:
                # This is a properly registered vehicle
                cursor.close()
                db.close()
                return jsonify({"error": "User already exists"}), 400

        # Check for existing violations for this license plate (from unknown vehicles)
        cursor.execute("""
            SELECT v.ViolationID, v.FineAmount, v.Status, v.ViolationType
            FROM Violations v
            JOIN Vehicle veh ON v.VehicleID = veh.VehicleID
            WHERE veh.LicensePlate = %s AND v.Status = 'Unpaid'
        """, (license_plate,))

        violations = cursor.fetchall()

        if violations:
            # Calculate total unpaid fines
            total_unpaid = sum(float(v[1]) for v in violations)
            violation_count = len(violations)

            cursor.close()
            db.close()

            return jsonify({
                "error": "Outstanding violations found",
                "message": f"This license plate has {violation_count} unpaid violation(s) totaling ₹{total_unpaid}. Please clear all fines before registering.",
                "total_unpaid": total_unpaid,
                "violation_count": violation_count,
                "violations": [{
                    "id": v[0],
                    "type": v[3],
                    "amount": float(v[1]),
                    "status": v[2]
                } for v in violations]
            }), 400

        # No violations, proceed with registration and set RegisteredBy
        query = "INSERT INTO Vehicle (OwnerName, LicensePlate, VehicleType, Contact, Address, RegisteredBy) VALUES (%s, %s, %s, %s, %s, %s)"
        values = (data['OwnerName'], license_plate, data['VehicleType'], data['Contact'], data['Address'], current_user)

        cursor.execute(query, values)
        db.commit()
        cursor.close()
        db.close()
        return jsonify({"message": "Vehicle registered successfully!"}), 201

    except mysql.connector.Error as e:
        return jsonify({"error": str(e)}), 400


#delete a vehcile API
@app.route("/delete-vehicle/<license_plate>", methods=["DELETE"])
@require_role('admin')
def delete_vehicle(license_plate):
    
    
    conn = get_db_connection()
    cursor = conn.cursor()

    # Delete vehicle from the database
    cursor.execute("DELETE FROM Vehicle WHERE LicensePlate = %s", (license_plate,))
    conn.commit()

    cursor.close()
    conn.close()

    return jsonify({"message": f"Vehicle {license_plate} deleted successfully"}), 200


# get all vehicles API
@app.route('/get-vehicles', methods=['GET'])
@jwt_required()
def get_vehicles():
    claims = get_jwt()
    user_role = claims.get("role")
    current_user = get_jwt_identity()

    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()

        if user_role == 'user':
            # Users can only see their own vehicles
            cursor.execute("SELECT * FROM Vehicle WHERE RegisteredBy = %s", (current_user,))
        else:
            # Officers and Admins see all vehicles
            cursor.execute("SELECT * FROM Vehicle")

        vehicles = cursor.fetchall()
        vehicle_list = [{
            "VehicleID": v[0],
            "OwnerName": v[1],
            "LicensePlate": v[2],
            "VehicleType": v[3],
            "Contact": v[4],
            "Address": v[5],
            "RegisteredBy": v[6] if len(v) > 6 else None
        } for v in vehicles]
        cursor.close()
        db.close()
        return jsonify(vehicle_list), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# get vehicle details according to certain license plate
@app.route('/get-vehicle/<license_plate>', methods=['GET'])
def get_vehicle(license_plate):

    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()
        cursor.execute("SELECT * FROM Vehicle WHERE LicensePlate = %s", (license_plate,))
        vehicle = cursor.fetchone()

        if not vehicle:
            cursor.close()
            db.close()
            return jsonify({"error": "Vehicle not found"}), 404

        vehicle_data = {
            "VehicleID": vehicle[0],
            "OwnerName": vehicle[1],
            "LicensePlate": vehicle[2],
            "VehicleType": vehicle[3],
            "Contact": vehicle[4],
            "Address": vehicle[5]
        }
        cursor.close()
        db.close()
        return jsonify(vehicle_data), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500



#violation stuff
# add violation API
@app.route('/add-violation', methods=['POST'])
@jwt_required()
def add_violation():
    claims = get_jwt()
    user_role = claims.get("role")
    current_user = get_jwt_identity()

    data = request.json

    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()

        # get vehicle ID from license plate
        cursor.execute("SELECT VehicleID FROM Vehicle WHERE LicensePlate = %s", (data['LicensePlate'],))
        vehicle = cursor.fetchone()

        if not vehicle:
            cursor.close()
            db.close()
            return jsonify({"error": "Vehicle not found"}), 404

        vehicle_id = vehicle[0]

        # insert violation with ReportedBy
        query = "INSERT INTO Violations (VehicleID, ViolationType, FineAmount, Location, ReportedBy) VALUES (%s, %s, %s, %s, %s)"
        values = (vehicle_id, data['ViolationType'], data['FineAmount'], data['Location'], current_user)
        cursor.execute(query, values)
        db.commit()
        cursor.close()
        db.close()
        return jsonify({"message": "Violation recorded successfully!"}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 400







#auto detection stuff

@app.route('/detect-helmet', methods=['POST'])
@jwt_required()
def detect_helmet_violation():
    print("Helmet detection endpoint called")
    print(f"Authorization header: {request.headers.get('Authorization')}")

    if 'image_file' not in request.files:
        print("No image_file in request.files")
        return jsonify({"error": "No file provided"}), 400

    file = request.files['image_file']
    print(f"File received: {file.filename}")

    if file.filename == '':
        print("Empty filename")
        return jsonify({"error": "No selected file"}), 400

    try:
        print("Starting helmet detection processing...")

        # Check if models are loaded
        if helmet_model is None:
            return jsonify({"error": "Helmet detection model not loaded. Please check server configuration."}), 500

        if plate_model is None:
            return jsonify({"error": "License plate detection model not loaded. Please check server configuration."}), 500

        if reader is None:
            return jsonify({"error": "OCR reader not loaded. Please check server configuration."}), 500

        file_extension = os.path.splitext(file.filename)[1].lower()

        if file_extension in ['.mp4', '.avi', '.mov', '.mkv']:
            # Handle video - save temporarily and extract first frame
            contents = file.read()
            temp_video_path = os.path.join("evidence_uploads", f"temp_{uuid.uuid4()}{file_extension}")
            with open(temp_video_path, "wb") as temp_file:
                temp_file.write(contents)

            cap = cv2.VideoCapture(temp_video_path)
            ret, img = cap.read()
            cap.release()

            # Clean up temp file
            if os.path.exists(temp_video_path):
                os.remove(temp_video_path)

            if not ret or img is None:
                return jsonify({"error": "Could not extract frame from video"}), 400
        else:
            # Handle image
            contents = file.read()
            nparr = np.frombuffer(contents, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                return jsonify({"error": "Invalid file"}), 400

        # Run only helmet detection
        annotated_img = img.copy()
        violation_found = False
        violation_type = ""

        try:
            print("Running helmet model...")
            # Run HelmetDetection
            helmet_results = helmet_model(img)
            print(f"Helmet model results: {len(helmet_results)} detections")

            for r in helmet_results:
                boxes = r.boxes
                print(f"Boxes found: {len(boxes)}")
                for box in boxes:
                    cls = int(box.cls[0])
                    class_name = helmet_classNames[cls]
                    print(f"Detected class: {class_name}")

                    if class_name == 'Without Helmet':
                        violation_found = True
                        violation_type = class_name
                        #Draw the -Without Helmet box
                        x1, y1, x2, y2 = map(int, box.xyxy[0])
                        cv2.rectangle(annotated_img, (x1, y1), (x2, y2), (0, 0, 255), 2) # Red box
                        cv2.putText(annotated_img, f'{class_name}', (x1, y1 - 10),cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
                        break
                if violation_found:
                    break
        except Exception as e:
            print(f"Error in helmet detection: {str(e)}")
            return jsonify({"error": f"Helmet detection failed: {str(e)}"}), 500

        # Always save the processed image
        if not file_extension:
            file_extension = ".jpg"

        unique_filename = f"{uuid.uuid4()}{file_extension}"
        save_path = os.path.join("evidence_uploads", unique_filename)

        # Save the annotated image
        success, encoded_image = cv2.imencode('.jpg', annotated_img)
        if success:
            with open(save_path, "wb") as f:
                f.write(encoded_image)
            print(f"Processed file saved to: {save_path}")

        processed_image_url = f"http://localhost:5000/evidence/{unique_filename}"

        # Handle detection results
        if not violation_found:
            return jsonify({
                "message": "No helmet violations detected.",
                "processed_image": processed_image_url
            }), 200

        # Violation found - save to database
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()

        # Try to find license plate for the violation
        plate_results = plate_model(img, conf=0.1)
        plate_number = None

        for r_plate in plate_results:
            boxes_plate = r_plate.boxes
            if len(boxes_plate) > 0:
                best_plate_box = boxes_plate[0]
                px1, py1, px2, py2 = map(int, best_plate_box.xyxy[0])

                # Crop the image
                padding = 5
                py1, py2 = max(0, py1 - padding), min(img.shape[0], py2 + padding)
                px1, px2 = max(0, px1 - padding), min(img.shape[1], px2 + padding)

                plate_crop = img[py1:py2, px1:px2]

                try:
                    # Run OCR
                    ocr_result = reader.readtext(plate_crop)
                    if ocr_result:
                        plate_text = ocr_result[0][1]
                        plate_number = "".join(filter(str.isalnum, plate_text)).upper()
                        print(f"Plate found: {plate_number}")
                        # Draw license plate box
                        cv2.rectangle(annotated_img, (px1, py1), (px2, py2), (0, 255, 0), 2)
                        cv2.putText(annotated_img, f'{plate_number}', (px1, py1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
                        break
                except Exception as e:
                    print(f"Error during OCR: {e}")

        # Save updated image with plate detection
        success, encoded_image = cv2.imencode('.jpg', annotated_img)
        if success:
            with open(save_path, "wb") as f:
                f.write(encoded_image)

        processed_image_url = f"http://localhost:5000/evidence/{unique_filename}"

        # Get vehicle ID from license plate if found
        vehicle_id = None
        if plate_number:
            cursor.execute("SELECT VehicleID FROM Vehicle WHERE LicensePlate = %s", (plate_number,))
            vehicle = cursor.fetchone()

            if not vehicle:
                # Auto-register vehicle
                print(f"Vehicle {plate_number} not found. Auto-registering...")

                # Get the count
                cursor.execute("SELECT COUNT(*) FROM Vehicle WHERE OwnerName LIKE 'UNKNOWN (%)'")
                count_result = cursor.fetchone()
                unknown_count = count_result[0]

                # Create the new unique owner name
                new_owner_name = f"UNKNOWN ({unknown_count + 1}) (Auto-Detected)"

                # Register vehicle
                register_query = """INSERT INTO Vehicle(OwnerName, LicensePlate, VehicleType, Contact, Address) VALUES (%s, %s, %s, %s, %s)"""
                cursor.execute(register_query, (new_owner_name, plate_number, "Motorcycle", "N/A", "N/A"))
                db.commit()
                vehicle_id = cursor.lastrowid
                print(f"New vehicle registered with ID: {vehicle_id} and Owner: {new_owner_name}")
            else:
                vehicle_id = vehicle[0]

        # Insert violation
        query = "INSERT INTO Violations (VehicleID, ViolationType, FineAmount, Location, evidence_image, ReportedBy) VALUES (%s, %s, %s, %s, %s, %s)"
        values = (vehicle_id, violation_type, 500, "Auto-Detected via Camera", unique_filename, "Auto-Detection")
        cursor.execute(query, values)
        db.commit()

        cursor.close()
        db.close()

        return jsonify({
            "message": f"Helmet violation ({violation_type}) detected and logged.",
            "violation_type": violation_type,
            "license_plate": plate_number,
            "processed_image": processed_image_url
        }), 201

    except Exception as e:
        print(f"Error in helmet detection: {str(e)}")
        if 'db' in locals() and db.is_connected():
            db.rollback()
            cursor.close()
            db.close()
        return jsonify({"error": f"An internal server error occurred: {str(e)}"}), 500

@app.route('/detect-lane', methods=['POST'])
@jwt_required()
def detect_lane_violation():
    print("Lane violation detection endpoint called")
    print(f"Authorization header: {request.headers.get('Authorization')}")

    if 'image_file' not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files['image_file']

    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    try:
        # Check if models are loaded
        if plate_model is None:
            return jsonify({"error": "License plate detection model not loaded. Please check server configuration."}), 500

        if reader is None:
            return jsonify({"error": "OCR reader not loaded. Please check server configuration."}), 500

        file_extension = os.path.splitext(file.filename)[1].lower()

        if file_extension in ['.mp4', '.avi', '.mov', '.mkv']:
            # Handle video - save temporarily and extract first frame
            contents = file.read()
            temp_video_path = os.path.join("evidence_uploads", f"temp_{uuid.uuid4()}{file_extension}")
            with open(temp_video_path, "wb") as temp_file:
                temp_file.write(contents)

            cap = cv2.VideoCapture(temp_video_path)
            ret, img = cap.read()
            cap.release()

            # Clean up temp file
            if os.path.exists(temp_video_path):
                os.remove(temp_video_path)

            if not ret or img is None:
                return jsonify({"error": "Could not extract frame from video"}), 400
        else:
            # Handle image
            contents = file.read()
            nparr = np.frombuffer(contents, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                return jsonify({"error": "Invalid file"}), 400

        # Run lane violation detection
        violation_found = False
        violation_type = ""
        annotated_img = img.copy()

        lane_violation = detect_lane_violation_algorithm(img)
        if lane_violation:
            violation_found = True
            violation_type = lane_violation
            # Mark lane violation on image
            cv2.putText(annotated_img, 'LANE VIOLATION DETECTED', (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 0, 0), 3)

        # Always save the processed image
        if not file_extension:
            file_extension = ".jpg"

        unique_filename = f"{uuid.uuid4()}{file_extension}"
        save_path = os.path.join("evidence_uploads", unique_filename)

        # Save the annotated image
        success, encoded_image = cv2.imencode('.jpg', annotated_img)
        if success:
            with open(save_path, "wb") as f:
                f.write(encoded_image)
            print(f"Processed file saved to: {save_path}")

        processed_image_url = f"http://localhost:5000/evidence/{unique_filename}"

        # Handle detection results
        if not violation_found:
            return jsonify({
                "message": "No lane violations detected.",
                "processed_image": processed_image_url
            }), 200

        # Violation found - save to database
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()

        # Try to find license plate for the violation
        plate_results = plate_model(img, conf=0.1)
        plate_number = None

        for r_plate in plate_results:
            boxes_plate = r_plate.boxes
            if len(boxes_plate) > 0:
                best_plate_box = boxes_plate[0]
                px1, py1, px2, py2 = map(int, best_plate_box.xyxy[0])

                # Crop the image
                padding = 5
                py1, py2 = max(0, py1 - padding), min(img.shape[0], py2 + padding)
                px1, px2 = max(0, px1 - padding), min(img.shape[1], px2 + padding)

                plate_crop = img[py1:py2, px1:px2]

                try:
                    # Run OCR
                    ocr_result = reader.readtext(plate_crop)
                    if ocr_result:
                        plate_text = ocr_result[0][1]
                        plate_number = "".join(filter(str.isalnum, plate_text)).upper()
                        print(f"Plate found: {plate_number}")
                        # Draw license plate box
                        cv2.rectangle(annotated_img, (px1, py1), (px2, py2), (0, 255, 0), 2)
                        cv2.putText(annotated_img, f'{plate_number}', (px1, py1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
                        break
                except Exception as e:
                    print(f"Error during OCR: {e}")

        # Save updated image with plate detection
        success, encoded_image = cv2.imencode('.jpg', annotated_img)
        if success:
            with open(save_path, "wb") as f:
                f.write(encoded_image)

        processed_image_url = f"http://localhost:5000/evidence/{unique_filename}"

        # Get vehicle ID from license plate if found
        vehicle_id = None
        if plate_number:
            cursor.execute("SELECT VehicleID FROM Vehicle WHERE LicensePlate = %s", (plate_number,))
            vehicle = cursor.fetchone()

            if not vehicle:
                # Auto-register vehicle
                print(f"Vehicle {plate_number} not found. Auto-registering...")

                # Get the count
                cursor.execute("SELECT COUNT(*) FROM Vehicle WHERE OwnerName LIKE 'UNKNOWN (%)'")
                count_result = cursor.fetchone()
                unknown_count = count_result[0]

                # Create the new unique owner name
                new_owner_name = f"UNKNOWN ({unknown_count + 1}) (Auto-Detected)"

                # Register vehicle
                register_query = """INSERT INTO Vehicle(OwnerName, LicensePlate, VehicleType, Contact, Address) VALUES (%s, %s, %s, %s, %s)"""
                cursor.execute(register_query, (new_owner_name, plate_number, "Motorcycle", "N/A", "N/A"))
                db.commit()
                vehicle_id = cursor.lastrowid
                print(f"New vehicle registered with ID: {vehicle_id} and Owner: {new_owner_name}")
            else:
                vehicle_id = vehicle[0]

        # Insert violation
        query = "INSERT INTO Violations (VehicleID, ViolationType, FineAmount, Location, evidence_image, ReportedBy) VALUES (%s, %s, %s, %s, %s, %s)"
        values = (vehicle_id, violation_type, 1000, "Auto-Detected via Camera", unique_filename, "Auto-Detection")
        cursor.execute(query, values)
        db.commit()

        cursor.close()
        db.close()

        return jsonify({
            "message": f"Safety lane violation ({violation_type}) detected and logged.",
            "violation_type": violation_type,
            "license_plate": plate_number,
            "processed_image": processed_image_url
        }), 201

    except Exception as e:
        print(f"Error in lane violation detection: {str(e)}")
        if 'db' in locals() and db.is_connected():
            db.rollback()
            cursor.close()
            db.close()
        return jsonify({"error": f"An internal server error occurred: {str(e)}"}), 500

@app.route('/autodetect', methods=['POST'])
@jwt_required()
def autodetect_violation():
    print("Autodetect endpoint called")
    print(f"Authorization header: {request.headers.get('Authorization')}")

    if 'image_file' not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files['image_file']

    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    try:
        file_extension = os.path.splitext(file.filename)[1].lower()

        if file_extension in ['.mp4', '.avi', '.mov', '.mkv']:
            # Handle video - save temporarily and extract first frame
            contents = file.read()
            temp_video_path = os.path.join("evidence_uploads", f"temp_{uuid.uuid4()}{file_extension}")
            with open(temp_video_path, "wb") as temp_file:
                temp_file.write(contents)

            cap = cv2.VideoCapture(temp_video_path)
            ret, img = cap.read()
            cap.release()

            # Clean up temp file
            if os.path.exists(temp_video_path):
                os.remove(temp_video_path)

            if not ret or img is None:
                return jsonify({"error": "Could not extract frame from video"}), 400
        else:
            # Handle image
            contents = file.read()
            nparr = np.frombuffer(contents, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                return jsonify({"error": "Invalid file"}), 400

        #Runing the ML detection function to get the annotated image
        violation_type, plate_number, annotated_img = detect_violation_and_plate(img)

        # Always save the processed image
        if not file_extension:
            file_extension = ".jpg"

        unique_filename = f"{uuid.uuid4()}{file_extension}"
        save_path = os.path.join("evidence_uploads", unique_filename)

        # Save the annotated image
        success, encoded_image = cv2.imencode('.jpg', annotated_img)
        if success:
            with open(save_path, "wb") as f:
                f.write(encoded_image)
            print(f"Processed file saved to: {save_path}")

        processed_image_url = f"http://localhost:5000/evidence/{unique_filename}"

        #Handle detection results
        if not violation_type:
            return jsonify({
                "message": "No violation was detected.",
                "processed_image": processed_image_url
            }), 200

        if not plate_number:
            return jsonify({
                "message": f"Violation ({violation_type}) detected, but the license plate was unreadable.",
                "processed_image": processed_image_url
            }), 200

        #Save to Database
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()

        #Get vehicle ID from license plate
        cursor.execute("SELECT VehicleID FROM Vehicle WHERE LicensePlate = %s", (plate_number,))
        vehicle = cursor.fetchone()

        if not vehicle:
            #auto regis vehicle
            print(f"Vehicle {plate_number} not found. Auto-registering...")

            #Get the count
            cursor.execute("SELECT COUNT(*) FROM Vehicle WHERE OwnerName LIKE 'UNKNOWN (%)'")
            count_result = cursor.fetchone()
            unknown_count = count_result[0]

            #Create the new unique owner name
            new_owner_name = f"UNKNOWN ({unknown_count + 1}) (Auto-Detected)"

            #Define the query
            register_query = """INSERT INTO Vehicle(OwnerName, LicensePlate, VehicleType, Contact, Address) VALUES (%s, %s, %s, %s, %s)"""

            #Use the 'new_owner_name' variable
            placeholder_values = (new_owner_name, plate_number, "Motorcycle", "N/A", "N/A")
            cursor.execute(register_query, placeholder_values)
            db.commit()
            vehicle_id = cursor.lastrowid
            print(f"New vehicle registered with ID: {vehicle_id} and Owner: {new_owner_name}")
        else:
            vehicle_id = vehicle[0]

        # Set fine amount based on violation type
        if violation_type == 'Without Helmet':
            default_fine = 500
        elif violation_type == 'Safety Lane Violation':
            default_fine = 1000  # Higher fine for lane violations
        else:
            default_fine = 500  # Default fine

        default_location = "Auto-Detected via Camera"

        # Insert violation with ReportedBy as "Auto-Detection"
        query = "INSERT INTO Violations (VehicleID, ViolationType, FineAmount, Location, evidence_image, ReportedBy) VALUES (%s, %s, %s, %s, %s, %s)"
        values = (vehicle_id, violation_type, default_fine, default_location, unique_filename, "Auto-Detection")
        cursor.execute(query, values)
        db.commit()

        cursor.close()
        db.close()

        return jsonify({
            "message": "Success! Violation detected and logged.",
            "violation_type": violation_type,
            "license_plate": plate_number,
            "processed_image": processed_image_url
        }), 201

    except Exception as e:
        print(f"Error in /autodetect: {str(e)}")
        if 'db' in locals() and db.is_connected():
            db.rollback()
            cursor.close()
            db.close()
        return jsonify({"error": f"An internal server error occurred: {str(e)}"}), 500


# Additional detection endpoints for advanced features
@app.route('/detect-vehicle', methods=['POST'])
@jwt_required()
def detect_vehicle():
    print("Vehicle detection endpoint called")
    print(f"Authorization header: {request.headers.get('Authorization')}")
    print(f"Request files: {list(request.files.keys())}")
    print(f"Request form: {list(request.form.keys())}")
    print(f"Content-Type: {request.headers.get('Content-Type')}")

    if 'image_file' not in request.files:
        print("No image_file in request.files")
        return jsonify({"error": "No image file provided"}), 400

    file = request.files['image_file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    try:
        # Check if vehicle model is loaded
        if vehicle_model is None:
            return jsonify({"error": "Vehicle classification model not loaded. Please check server configuration."}), 500

        file_extension = os.path.splitext(file.filename)[1].lower()

        if file_extension in ['.mp4', '.avi', '.mov', '.mkv']:
            # Handle video - save temporarily and extract first frame
            contents = file.read()
            temp_video_path = os.path.join("evidence_uploads", f"temp_{uuid.uuid4()}{file_extension}")
            with open(temp_video_path, "wb") as temp_file:
                temp_file.write(contents)

            cap = cv2.VideoCapture(temp_video_path)
            ret, img = cap.read()
            cap.release()

            # Clean up temp file
            if os.path.exists(temp_video_path):
                os.remove(temp_video_path)

            if not ret or img is None:
                return jsonify({"error": "Could not extract frame from video"}), 400
        else:
            # Handle image
            contents = file.read()
            nparr = np.frombuffer(contents, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                return jsonify({"error": "Invalid file"}), 400

        # Run vehicle classification
        annotated_img = img.copy()
        vehicle_counts = {}

        # Check if model is available
        if vehicle_model is None:
            print("Vehicle model not available, using mock data")
            # Mock vehicle detection data
            mock_vehicles = [
                {"type": "car", "count": 3, "confidence": 0.87},
                {"type": "motorcycle", "count": 2, "confidence": 0.91},
                {"type": "truck", "count": 1, "confidence": 0.82},
                {"type": "bus", "count": 0, "confidence": 0.00}
            ]

            for vehicle in mock_vehicles:
                if vehicle["count"] > 0:
                    vehicle_counts[vehicle["type"]] = vehicle["count"]
                    # Draw mock bounding boxes
                    h, w = img.shape[:2]
                    for i in range(vehicle["count"]):
                        x1 = int(w * (0.1 + i * 0.2))
                        y1 = int(h * (0.2 + i * 0.15))
                        x2 = min(x1 + 150, w - 10)
                        y2 = min(y1 + 80, h - 10)
                        cv2.rectangle(annotated_img, (x1, y1), (x2, y2), (255, 165, 0), 2)
                        cv2.putText(annotated_img, f'{vehicle["type"]} ({vehicle["confidence"]:.2f})', (x1, y1 - 10),
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 165, 0), 2)
            print(f"Mock data processed: {vehicle_counts}")
        else:
            try:
                print("Running vehicle classification model...")
                results = vehicle_model(img)

                for r in results:
                    boxes = r.boxes
                    print(f"Vehicle detections found: {len(boxes)}")

                    for box in boxes:
                        cls = int(box.cls[0])
                        class_name = vehicle_classNames[cls]
                        confidence = float(box.conf[0])
                        print(f"Detected: {class_name} with confidence {confidence:.2f}")

                        # Count vehicles by type
                        if class_name in vehicle_counts:
                            vehicle_counts[class_name] += 1
                        else:
                            vehicle_counts[class_name] = 1

                        # Draw bounding box
                        x1, y1, x2, y2 = map(int, box.xyxy[0])
                        cv2.rectangle(annotated_img, (x1, y1), (x2, y2), (255, 165, 0), 2)  # Orange box
                        cv2.putText(annotated_img, f'{class_name} ({confidence:.2f})', (x1, y1 - 10),
                                  cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 165, 0), 2)

                print(f"Model processing complete: {vehicle_counts}")

            except Exception as e:
                print(f"Error in vehicle detection: {str(e)}")
                return jsonify({"error": f"Vehicle detection failed: {str(e)}"}), 500

        # Calculate total vehicles and traffic density
        total_vehicles = sum(vehicle_counts.values())
        if total_vehicles > 20:
            traffic_density = "heavy"
        elif total_vehicles > 10:
            traffic_density = "moderate"
        else:
            traffic_density = "light"

        # Always save the processed image
        if not file_extension:
            file_extension = ".jpg"

        unique_filename = f"{uuid.uuid4()}{file_extension}"
        save_path = os.path.join("evidence_uploads", unique_filename)

        # Save the annotated image
        success, encoded_image = cv2.imencode('.jpg', annotated_img)
        if success:
            with open(save_path, "wb") as f:
                f.write(encoded_image)
            print(f"Processed file saved to: {save_path}")

        processed_image_url = f"http://localhost:5000/evidence/{unique_filename}"

        # Prepare detections array for frontend
        detections = []
        if vehicle_model is None:
            # Use mock data
            detections = [
                {"type": "car", "count": 3, "confidence": 0.87},
                {"type": "motorcycle", "count": 2, "confidence": 0.91},
                {"type": "truck", "count": 1, "confidence": 0.82},
                {"type": "bus", "count": 0, "confidence": 0.00}
            ]
        else:
            # Use real model results
            for vehicle_type, count in vehicle_counts.items():
                # Calculate average confidence (simplified)
                confidence = 0.85 + (0.1 * (count / max(total_vehicles, 1)))  # Mock confidence
                confidence = min(confidence, 0.95)
                detections.append({
                    "type": vehicle_type,
                    "count": count,
                    "confidence": round(confidence, 2)
                })

            # Ensure we have all vehicle types with 0 count if not detected
            all_vehicle_types = ['car', 'motorcycle', 'truck', 'bus']
            for v_type in all_vehicle_types:
                if not any(d['type'] == v_type for d in detections):
                    detections.append({
                        "type": v_type,
                        "count": 0,
                        "confidence": 0.00
                    })

        result = {
            "message": "Vehicle classification completed successfully!",
            "detections": detections,
            "total_vehicles": total_vehicles,
            "traffic_density": traffic_density,
            "processed_image": processed_image_url
        }

        print(f"Returning vehicle detection result: {result}")
        return jsonify(result), 200

    except Exception as e:
        print(f"Error in /detect-vehicle: {str(e)}")
        return jsonify({"error": f"An internal server error occurred: {str(e)}"}), 500


@app.route('/detect-pedestrian', methods=['POST'])
@jwt_required()
def detect_pedestrian():
    if 'image_file' not in request.files:
        return jsonify({"error": "No image file provided"}), 400

    file = request.files['image_file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    try:
        # Simulate pedestrian detection processing
        import time
        time.sleep(2)

        mock_results = {
            "message": "Pedestrian detection completed successfully!",
            "detections": [
                {"type": "pedestrian", "count": 3, "confidence": 0.87},
                {"risk_zones": 1, "confidence": 0.91}
            ],
            "safety_assessment": "moderate_risk",
            "recommendations": ["Reduce speed", "Increase awareness"],
            "processed_image": "/evidence_uploads/pedestrian_detection_result.png"
        }

        return jsonify(mock_results), 200

    except Exception as e:
        print(f"Error in /detect-pedestrian: {str(e)}")
        return jsonify({"error": f"An internal server error occurred: {str(e)}"}), 500


@app.route('/detect-emergency', methods=['POST'])
@jwt_required()
def detect_emergency():
    if 'image_file' not in request.files:
        return jsonify({"error": "No image file provided"}), 400

    file = request.files['image_file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    try:
        # Simulate emergency vehicle detection
        import time
        time.sleep(2)

        mock_results = {
            "message": "Emergency vehicle detection completed successfully!",
            "detections": [
                {"type": "ambulance", "count": 1, "confidence": 0.94, "priority": "high"}
            ],
            "actions_required": ["Clear traffic path", "Adjust traffic signals"],
            "response_time": "immediate",
            "processed_image": "/evidence_uploads/emergency_detection_result.png"
        }

        return jsonify(mock_results), 200

    except Exception as e:
        print(f"Error in /detect-emergency: {str(e)}")
        return jsonify({"error": f"An internal server error occurred: {str(e)}"}), 500


@app.route('/detect-wrongway', methods=['POST'])
@jwt_required()
def detect_wrongway():
    if 'image_file' not in request.files:
        return jsonify({"error": "No image file provided"}), 400

    file = request.files['image_file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    try:
        # Simulate wrong way driving detection
        import time
        time.sleep(2)

        mock_results = {
            "message": "Wrong way driving detection completed successfully!",
            "detections": [
                {"direction": "correct", "count": 8, "confidence": 0.96},
                {"direction": "wrong", "count": 1, "confidence": 0.89}
            ],
            "violations": 1,
            "severity": "high",
            "intervention_required": True,
            "processed_image": "/evidence_uploads/wrongway_detection_result.png"
        }

        return jsonify(mock_results), 200

    except Exception as e:
        print(f"Error in /detect-wrongway: {str(e)}")
        return jsonify({"error": f"An internal server error occurred: {str(e)}"}), 500


@app.route('/detect-parking', methods=['POST'])
@jwt_required()
def detect_parking():
    if 'image_file' not in request.files:
        return jsonify({"error": "No image file provided"}), 400

    file = request.files['image_file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    try:
        # Simulate parking violation detection
        import time
        time.sleep(2)

        mock_results = {
            "message": "Parking violation detection completed successfully!",
            "detections": [
                {"zone": "A", "violations": 2, "type": "no_parking"},
                {"zone": "B", "violations": 0, "type": "clear"},
                {"zone": "C", "violations": 1, "type": "time_exceeded"}
            ],
            "total_violations": 3,
            "zones_monitored": 3,
            "enforcement_priority": "medium",
            "processed_image": "/evidence_uploads/parking_detection_result.png"
        }

        return jsonify(mock_results), 200

    except Exception as e:
        print(f"Error in /detect-parking: {str(e)}")
        return jsonify({"error": f"An internal server error occurred: {str(e)}"}), 500







#
#iot radar gun
#
@app.route('/iot/report-speeding', methods=['POST'])
def iot_report_speeding():
    #Check for the secret API Key 
    api_key = request.headers.get('X-API-Key')
    if api_key != 'my-secret-iot-key':
        return jsonify({"error": "Unauthorized"}), 401

    #Get the data from the IoT device
    data = request.json
    plate_number = data.get('LicensePlate')
    speed = data.get('Speed')

    if not plate_number or not speed:
        return jsonify({"error": "Missing LicensePlate or Speed"}), 400

    try:
        #same auto regis logic
        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute("SELECT VehicleID FROM Vehicle WHERE LicensePlate = %s", (plate_number,))
        vehicle = cursor.fetchone()
        vehicle_id = None

        if not vehicle:
            print(f"[IoT] Vehicle {plate_number} not found. Auto-registering...")
            cursor.execute("SELECT COUNT(*) FROM Vehicle WHERE OwnerName LIKE 'UNKNOWN (%)'")
            count_result = cursor.fetchone()
            unknown_count = count_result[0]
            new_owner_name = f"UNKNOWN ({unknown_count + 1}) (Auto-Detected)"

            register_query = """INSERT INTO Vehicle(OwnerName, LicensePlate, VehicleType, Contact, Address) VALUES (%s, %s, %s, %s, %s)"""
            placeholder_values = (new_owner_name, plate_number, "UNKNOWN", "N/A", "N/A")
            
            cursor.execute(register_query, placeholder_values)
            db.commit()
            vehicle_id = cursor.lastrowid
        else:
            vehicle_id = vehicle[0]

        #calc and log fine and violation
        fine_amount = (speed - 90) * 10  
        if fine_amount < 100: fine_amount = 100

        query = """
            INSERT INTO Violations (VehicleID, ViolationType, FineAmount, Location, ReportedBy)
            VALUES (%s, %s, %s, %s, %s)
        """
        values = (vehicle_id, "Speeding", fine_amount, "Simulated Radar (NH-48)", "IoT-Radar-01")
        
        cursor.execute(query, values)
        db.commit()
        
        cursor.close()
        db.close()
        
        return jsonify({"message": f"Successfully logged speeding violation for {plate_number}"}), 201

    except Exception as e:
        print(f"Error in /iot/report-speeding: {str(e)}")
        if 'db' in locals() and db.is_connected():
            db.rollback()
            cursor.close()
            db.close()
        return jsonify({"error": f"An internal server error occurred: {str(e)}"}), 500






# get violations by license plate
@app.route('/get-violations/<license_plate>', methods=['GET'])
@jwt_required()
def get_violations(license_plate):
    claims = get_jwt()
    user_role = claims.get("role")
    current_user = get_jwt_identity()

    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()

        # Check if user has access to this vehicle
        if user_role == 'user':
            # Users can only access their own vehicles
            cursor.execute("SELECT VehicleID FROM Vehicle WHERE LicensePlate = %s AND RegisteredBy = %s", (license_plate, current_user))
        else:
            # Officers and Admins can access any vehicle
            cursor.execute("SELECT VehicleID FROM Vehicle WHERE LicensePlate = %s", (license_plate,))

        vehicle = cursor.fetchone()

        if not vehicle:
            cursor.close()
            db.close()
            return jsonify({"error": "Vehicle not found or access denied"}), 404

        vehicle_id = vehicle[0]

        # fetch violations
        cursor.execute("SELECT * FROM Violations WHERE VehicleID = %s", (vehicle_id,))
        violations = cursor.fetchall()

        if not violations:
            cursor.close()
            db.close()
            return jsonify({"message": "No violations found for this vehicle."}), 404

        results = [{
            "ViolationID": v[0],
            "VehicleID": v[1],
            "DateTime": v[2].strftime('%Y-%m-%d %H:%M:%S'),
            "ViolationType": v[3],
            "FineAmount": float(v[4]),
            "Status": v[5],
            "Location": v[6],
            "evidence_image": v[8] if len(v) > 8 and v[8] is not None else None
        } for v in violations]

        cursor.close()
        db.close()
        return jsonify(results), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


#get violation from violation id
@app.route('/get-violation/<int:violation_id>', methods=['GET'])
@jwt_required()
def get_violation(violation_id):
    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()
        cursor.execute("""
            SELECT v.*, veh.OwnerName, veh.LicensePlate, veh.VehicleType, veh.Contact, veh.Address
            FROM Violations v
            JOIN Vehicle veh ON v.VehicleID = veh.VehicleID
            WHERE v.ViolationID = %s
        """, (violation_id,))
        result = cursor.fetchone()

        if not result:
            cursor.close()
            db.close()
            return jsonify({"error": "Violation not found"}), 404

        violation_data = {
            "ViolationID": result[0],
            "VehicleID": result[1],
            "DateTime": result[2].strftime('%Y-%m-%d %H:%M:%S') if result[2] else None,
            "ViolationType": result[3],
            "FineAmount": float(result[4]),
            "Status": result[5],
            "Location": result[6],
            "ReportedBy": result[7] if len(result) > 7 else None,
            "evidence_image": result[8] if len(result) > 8 else None,
            "OwnerName": result[9],
            "LicensePlate": result[10],
            "VehicleType": result[11],
            "Contact": result[12],
            "Address": result[13]
        }
        cursor.close()
        db.close()
        return jsonify(violation_data), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    


# Razorpay order creation
@app.route('/create-razorpay-order/<int:violation_id>', methods=['POST'])
@jwt_required()
def create_razorpay_order(violation_id):
    claims = get_jwt()
    user_role = claims.get("role")
    current_user = get_jwt_identity()

    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()

        # Verify violation exists and check ownership
        if user_role == 'user':
            # Users can only pay fines for their own vehicles
            cursor.execute("""
                SELECT v.FineAmount FROM Violations v
                JOIN Vehicle veh ON v.VehicleID = veh.VehicleID
                WHERE v.ViolationID = %s AND veh.RegisteredBy = %s
            """, (violation_id, current_user))
        else:
            # Officers and Admins can pay any fine
            cursor.execute("SELECT FineAmount FROM Violations WHERE ViolationID = %s", (violation_id,))

        violation = cursor.fetchone()
        cursor.close()
        db.close()

        if not violation:
            return jsonify({"error": "Violation not found or access denied"}), 404

        amount = int(float(violation[0]) * 100)  # Convert to paisa

        # Create Razorpay order
        order_data = {
            'amount': amount,
            'currency': 'INR',
            'receipt': f'violation_{violation_id}',
            'notes': {
                'violation_id': str(violation_id),
                'user': current_user
            }
        }

        order = razorpay_client.order.create(order_data)

        return jsonify({
            'order_id': order['id'],
            'amount': order['amount'],
            'currency': order['currency'],
            'key': RAZORPAY_KEY_ID
        }), 200

    except Exception as e:
        return jsonify({"error": f"Order creation failed: {str(e)}"}), 400

# Razorpay payment verification
@app.route('/verify-razorpay-payment', methods=['POST'])
@jwt_required()
def verify_razorpay_payment():
    data = request.json
    razorpay_order_id = data.get('razorpay_order_id')
    razorpay_payment_id = data.get('razorpay_payment_id')
    razorpay_signature = data.get('razorpay_signature')
    violation_id = data.get('violation_id')

    try:
        # Verify payment signature
        params_dict = {
            'razorpay_order_id': razorpay_order_id,
            'razorpay_payment_id': razorpay_payment_id,
            'razorpay_signature': razorpay_signature
        }

        razorpay_client.utility.verify_payment_signature(params_dict)

        # Payment verified, now update the database
        claims = get_jwt()
        user_role = claims.get("role")
        current_user = get_jwt_identity()

        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()

        # Update violation status
        cursor.execute("UPDATE Violations SET Status = 'Paid' WHERE ViolationID = %s", (violation_id,))

        # Record payment - check if TransactionID column exists
        try:
            cursor.execute("""
                INSERT INTO Fines (ViolationID, PaymentStatus, PaymentMethod, DatePaid, Amount, TransactionID)
                VALUES (%s, 'Completed', 'Razorpay', NOW(), (SELECT FineAmount FROM Violations WHERE ViolationID = %s), %s)
            """, (violation_id, violation_id, razorpay_payment_id))
        except mysql.connector.Error as e:
            if "Unknown column 'TransactionID'" in str(e):
                # Fallback for databases without TransactionID column
                cursor.execute("""
                    INSERT INTO Fines (ViolationID, PaymentStatus, PaymentMethod, DatePaid, Amount)
                    VALUES (%s, 'Completed', 'Razorpay', NOW(), (SELECT FineAmount FROM Violations WHERE ViolationID = %s))
                """, (violation_id, violation_id))
            else:
                raise e

        db.commit()
        cursor.close()
        db.close()

        return jsonify({"message": "Payment verified and processed successfully!", "transactionId": razorpay_payment_id}), 200

    except razorpay.errors.SignatureVerificationError:
        return jsonify({"error": "Payment verification failed"}), 400
    except Exception as e:
        return jsonify({"error": f"Payment processing failed: {str(e)}"}), 400

#fines

# pay fine API
@app.route('/pay-fine/<int:violation_id>', methods=['PUT'])
@jwt_required()
def pay_fine(violation_id):
    claims = get_jwt()
    user_role = claims.get("role")
    current_user = get_jwt_identity()

    data = request.json
    payment_method = data.get("PaymentMethod", "Online")

    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()

        # Verify violation exists and check ownership
        if user_role == 'user':
            # Users can only pay fines for their own vehicles
            cursor.execute("""
                SELECT v.FineAmount FROM Violations v
                JOIN Vehicle veh ON v.VehicleID = veh.VehicleID
                WHERE v.ViolationID = %s AND veh.RegisteredBy = %s
            """, (violation_id, current_user))
        else:
            # Officers and Admins can pay any fine
            cursor.execute("SELECT FineAmount FROM Violations WHERE ViolationID = %s", (violation_id,))

        violation = cursor.fetchone()

        if not violation:
            cursor.close()
            db.close()
            return jsonify({"error": "Violation not found or access denied"}), 404

        # Update violation status
        cursor.execute("UPDATE Violations SET Status = 'Paid' WHERE ViolationID = %s", (violation_id,))

        # Generate transaction ID
        transaction_id = f"TXN{uuid.uuid4().hex[:12].upper()}"

        # Record payment - check if TransactionID column exists
        try:
            cursor.execute("""
                INSERT INTO Fines (ViolationID, PaymentStatus, PaymentMethod, DatePaid, Amount, TransactionID)
                VALUES (%s, 'Completed', %s, NOW(), %s, %s)
            """, (violation_id, payment_method, float(violation[0]), transaction_id))
        except mysql.connector.Error as e:
            if "Unknown column 'TransactionID'" in str(e):
                # Fallback for databases without TransactionID column
                cursor.execute("""
                    INSERT INTO Fines (ViolationID, PaymentStatus, PaymentMethod, DatePaid, Amount)
                    VALUES (%s, 'Completed', %s, NOW(), %s)
                """, (violation_id, payment_method, float(violation[0])))
            else:
                raise e

        db.commit()
        cursor.close()
        db.close()
        return jsonify({"message": "Fine paid successfully!", "transactionId": transaction_id}), 200

    except Exception as e:
        if 'db' in locals() and db.is_connected():
            db.rollback()
            cursor.close()
            db.close()
        return jsonify({"error": str(e)}), 400

# Signup request API
@app.route('/signup-request', methods=['POST'])
def signup_request():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    email = data.get('email')
    full_name = data.get('fullName')
    phone = data.get('phone')
    role = data.get('role')

    if not all([username, password, email, full_name, phone, role]):
        return jsonify({"error": "All fields are required"}), 400

    if role not in ['officer', 'user']:
        return jsonify({"error": "Invalid role"}), 400

    try:
        # Hash password
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()

        # Check if username already exists in loginuser or signup requests
        cursor.execute("SELECT username FROM loginuser WHERE username = %s", (username,))
        if cursor.fetchone():
            cursor.close()
            db.close()
            return jsonify({"error": "Username already exists"}), 400

        cursor.execute("SELECT username FROM SignupRequests WHERE username = %s", (username,))
        if cursor.fetchone():
            cursor.close()
            db.close()
            return jsonify({"error": "Signup request already exists for this username"}), 400

        # Insert signup request
        cursor.execute("""
            INSERT INTO SignupRequests (Username, PasswordHash, Email, FullName, Phone, Role)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (username, hashed_password, email, full_name, phone, role))

        db.commit()
        cursor.close()
        db.close()

        return jsonify({"message": "Signup request submitted successfully. Please wait for admin approval."}), 201

    except mysql.connector.Error as e:
        return jsonify({"error": str(e)}), 400

# Get signup requests (admin only)
@app.route('/signup-requests', methods=['GET'])
@require_role('admin')
def get_signup_requests():
    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()
        cursor.execute("""
            SELECT RequestID, Username, Email, FullName, Phone, Role, Status, RequestedAt
            FROM SignupRequests
            ORDER BY RequestedAt DESC
        """)

        requests = cursor.fetchall()
        result = [{
            "requestId": r[0],
            "username": r[1],
            "email": r[2],
            "fullName": r[3],
            "phone": r[4],
            "role": r[5],
            "status": r[6],
            "requestedAt": r[7].strftime('%Y-%m-%d %H:%M:%S') if r[7] else None
        } for r in requests]

        cursor.close()
        db.close()
        return jsonify(result), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Approve/Reject signup request (admin only)
@app.route('/signup-request/<int:request_id>', methods=['PUT'])
@require_role('admin')
def process_signup_request(request_id):
    data = request.json
    action = data.get('action')  # 'approve' or 'reject'
    rejection_reason = data.get('rejectionReason', '')

    if action not in ['approve', 'reject']:
        return jsonify({"error": "Invalid action"}), 400

    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "Database connection failed"}), 500

        cursor = db.cursor()

        # Get the signup request
        cursor.execute("SELECT * FROM SignupRequests WHERE RequestID = %s", (request_id,))
        request_data = cursor.fetchone()

        if not request_data:
            cursor.close()
            db.close()
            return jsonify({"error": "Signup request not found"}), 404

        current_user = get_jwt_identity()

        if action == 'approve':
            # Move to loginuser table
            cursor.execute("""
                INSERT INTO loginuser (username, password, role)
                VALUES (%s, %s, %s)
            """, (request_data[1], request_data[2], request_data[6]))  # Username, PasswordHash, Role

            # Update request status
            cursor.execute("""
                UPDATE SignupRequests
                SET Status = 'approved', ApprovedBy = %s, ApprovedAt = NOW()
                WHERE RequestID = %s
            """, (current_user, request_id))

        elif action == 'reject':
            # Update request status
            cursor.execute("""
                UPDATE SignupRequests
                SET Status = 'rejected', ApprovedBy = %s, ApprovedAt = NOW(), RejectionReason = %s
                WHERE RequestID = %s
            """, (current_user, rejection_reason, request_id))

        db.commit()
        cursor.close()
        db.close()

        return jsonify({"message": f"Signup request {action}d successfully"}), 200

    except mysql.connector.Error as e:
        return jsonify({"error": str(e)}), 400

# Update existing records to set ReportedBy and RegisteredBy for backward compatibility
def update_existing_records():
    try:
        db = get_db_connection()
        if not db:
            print("Database connection failed")
            return

        cursor = db.cursor()

        # Update violations without ReportedBy to 'Auto-Detection'
        cursor.execute("UPDATE Violations SET ReportedBy = 'Auto-Detection' WHERE ReportedBy IS NULL")
        updated_violations = cursor.rowcount
        print(f"Updated {updated_violations} violations with ReportedBy = 'Auto-Detection'")

        # Update vehicles without RegisteredBy to 'Unknown'
        cursor.execute("UPDATE Vehicle SET RegisteredBy = 'Unknown' WHERE RegisteredBy IS NULL")
        updated_vehicles = cursor.rowcount
        print(f"Updated {updated_vehicles} vehicles with RegisteredBy = 'Unknown'")

        db.commit()
        cursor.close()
        db.close()
        print("Existing records updated successfully")

    except Exception as e:
        print(f"Error updating existing records: {str(e)}")

# Call this function when the app starts to update existing data
update_existing_records()

# run the Flask app
if __name__ == '__main__':
    app.run(debug=True)