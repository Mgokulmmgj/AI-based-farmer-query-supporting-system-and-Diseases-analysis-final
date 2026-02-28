import os
import warnings
import logging
import json

os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'

warnings.filterwarnings('ignore', category=FutureWarning)
warnings.filterwarnings('ignore', category=DeprecationWarning)

logging.getLogger('tensorflow').setLevel(logging.ERROR)
logging.getLogger('absl').setLevel(logging.ERROR)
logging.getLogger('transformers').setLevel(logging.ERROR)

from flask import Flask, render_template, request, jsonify
import numpy as np
from PIL import Image
import tensorflow as tf
from keras.applications.mobilenet_v2 import preprocess_input

app = Flask(__name__, template_folder="../templates", static_folder="../static")

UPLOAD_FOLDER = "static/uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Load QA Database
try:
    with open("backend/qaDatabase.json", "r") as f:
        qa_data = json.load(f)
    print("✅ QA Database loaded successfully")
except FileNotFoundError:
    print("❌ Error: qaDatabase.json not found in backend/")
    qa_data = []

# Model paths
MODEL_PATH = "backend/model/sugarcane_disease_model.h5"
CLASS_PATH = "backend/model/classes.json"

model = None
classes = []

# Load Model
try:
    if os.path.exists(MODEL_PATH) and os.path.exists(CLASS_PATH):
        model = tf.keras.models.load_model(MODEL_PATH)
        with open(CLASS_PATH) as f:
            classes = json.load(f)
        print("✅ TensorFlow Model loaded successfully")
        print(f"   Classes: {classes}")
    else:
        print("⚠️  Model files not found. Image analysis will not work.")
        print(f"   Expected: {MODEL_PATH}")
        print(f"   Expected: {CLASS_PATH}")
except Exception as e:
    print(f"❌ Error loading model: {e}")


def find_answer_from_qa(question):
    """
    Search QA database for matching question
    Uses case-insensitive substring matching
    """
    question_lower = question.lower()
    for qa in qa_data:
        if qa["question"].lower() in question_lower or question_lower in qa["question"].lower():
            return qa["answer"]
    return None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/ask", methods=["POST"])
def ask():
    """
    Handle text queries
    - First checks QA database for exact/partial match
    - Returns answer if found
    """
    try:
        data = request.get_json()
        question = data.get("question", "").strip()

        if not question:
            return jsonify({"answer": "Please ask a valid question"}), 400

        print(f"📝 Question received: {question}")

        # Search QA database
        dataset_answer = find_answer_from_qa(question)
        
        if dataset_answer:
            print("✅ Answer found in database")
            answer = dataset_answer
        else:
            print("⚠️  Answer not in database, using fallback")
            answer = (
                "I don't have a specific answer to this question in my database. "
                "Please try rephrasing your question or ask about: "
                "Sugarcane, Wheat, Rice, Maize, Cotton, Groundnut, or Soybean."
            )
            
        return jsonify({"answer": answer})

    except Exception as e:
        print(f"❌ Error in /ask: {str(e)}")
        return jsonify({"answer": f"Server error: {str(e)}"}), 500


@app.route("/upload", methods=["POST"])
def upload():
    """
    Handle image uploads for crop disease analysis
    ⚠️ CRITICAL FIX: Uses correct MobileNetV2 preprocessing
    """
    try:
        if not request.files or 'image' not in request.files:
            return jsonify({"result": "No image provided"}), 400

        file = request.files["image"]
        
        if file.filename == '':
            return jsonify({"result": "No file selected"}), 400

        # Check if model is loaded
        if model is None:
            return jsonify({
                "result": "Image analysis model not loaded. Please check backend/model/"
            }), 503

        # Save uploaded file
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
        file.save(filepath)
        print(f"📷 Image saved: {filepath}")

        try:
            # ============================================
            # FIX #1: Load image as RGB
            # ============================================
            img = Image.open(filepath).convert("RGB")
            
            # ============================================
            # FIX #2: Resize to correct size (224x224)
            # ============================================
            img = img.resize((224, 224))
            
            # ============================================
            # FIX #3: Convert to numpy array (float32)
            # ============================================
            img_array = np.array(img, dtype=np.float32)
            
            # ============================================
            # FIX #4: Add batch dimension
            # ============================================
            img_array = np.expand_dims(img_array, axis=0)
            
            # ============================================
            # FIX #5: CRITICAL - Use MobileNetV2 preprocessing
            # This is the key fix for accuracy!
            # ============================================
            img_array = preprocess_input(img_array)
            
            print(f"   Image shape: {img_array.shape}")
            print(f"   Preprocessed range: [{img_array.min():.4f}, {img_array.max():.4f}]")
            
            # ============================================
            # Make prediction
            # ============================================
            pred = model.predict(img_array, verbose=0)
            
            # Get top prediction
            disease_index = int(np.argmax(pred))
            disease = classes[disease_index]
            confidence = float(np.max(pred)) * 100
            
            # Get all predictions (sorted)
            all_predictions = {
                classes[i]: float(pred[0][i]) * 100 
                for i in range(len(classes))
            }
            all_predictions = dict(
                sorted(all_predictions.items(), 
                       key=lambda x: x[1], 
                       reverse=True)
            )
            
            print(f"✅ Prediction: {disease} ({confidence:.2f}%)")
            print(f"   All predictions: {all_predictions}")

            return jsonify({
                "result": disease,
                "confidence": round(confidence, 2),
                "all_predictions": all_predictions
            })

        except Exception as e:
            print(f"❌ Error processing image: {str(e)}")
            import traceback
            traceback.print_exc()
            return jsonify({
                "result": f"Error processing image: {str(e)}"
            }), 400

    except Exception as e:
        print(f"❌ Error in /upload: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"result": f"Server error: {str(e)}"}), 500


if __name__ == "__main__":
    print("\n" + "="*60)
    print("🌾 AgriMind Flask Server Starting...")
    print("="*60)
    print("✅ QA Database: Loaded")
    print(f"✅ Model Status: {'Loaded' if model else 'Not found (optional)'}")
    print(f"✅ Classes: {classes if classes else 'Not loaded'}")
    print("✅ Server: Running on http://127.0.0.1:5000")
    print("="*60 + "\n")
    
    app.run(debug=True)