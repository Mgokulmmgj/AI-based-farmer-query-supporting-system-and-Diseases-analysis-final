"""
Crop Disease Analysis Module
Uses pre-trained MobileNetV2 model with correct preprocessing
"""

import os
import json
import numpy as np
from PIL import Image
import tensorflow as tf
from keras.applications.mobilenet_v2 import preprocess_input

# Model configuration
MODEL_PATH = "backend/model/sugarcane_disease_model.h5"
CLASS_PATH = "backend/model/classes.json"
IMG_SIZE = 224

# Load model and classes
def load_model():
    """Load TensorFlow model and class names"""
    try:
        if not os.path.exists(MODEL_PATH) or not os.path.exists(CLASS_PATH):
            print(f"❌ Model files not found!")
            print(f"   Model: {MODEL_PATH}")
            print(f"   Classes: {CLASS_PATH}")
            return None, None
        
        model = tf.keras.models.load_model(MODEL_PATH)
        
        with open(CLASS_PATH, 'r') as f:
            classes = json.load(f)
        
        print("✅ Model loaded successfully")
        print(f"   Classes: {classes}")
        
        return model, classes
    
    except Exception as e:
        print(f"❌ Error loading model: {e}")
        return None, None


def analyze_image(image_path, model=None, classes=None):
    """
    Analyze a single image for crop disease
    
    Args:
        image_path: Path to image file
        model: TensorFlow model (loads if None)
        classes: Class names list (loads if None)
    
    Returns:
        dict: {
            'success': bool,
            'disease': str,
            'confidence': float,
            'all_predictions': dict,
            'error': str (if any)
        }
    """
    
    # Load model if not provided
    if model is None or classes is None:
        model, classes = load_model()
        if model is None:
            return {
                'success': False,
                'error': 'Model not loaded'
            }
    
    try:
        # Check if file exists
        if not os.path.exists(image_path):
            return {
                'success': False,
                'error': f'Image file not found: {image_path}'
            }
        
        # Load and preprocess image
        print(f"\n📷 Analyzing: {image_path}")
        
        # ============================================
        # Step 1: Load image as RGB
        # ============================================
        img = Image.open(image_path).convert('RGB')
        print(f"   Original size: {img.size}")
        
        # ============================================
        # Step 2: Resize to 224x224
        # ============================================
        img = img.resize((IMG_SIZE, IMG_SIZE))
        
        # ============================================
        # Step 3: Convert to numpy array
        # ============================================
        img_array = np.array(img, dtype=np.float32)
        
        # ============================================
        # Step 4: Add batch dimension
        # ============================================
        img_array = np.expand_dims(img_array, axis=0)
        
        # ============================================
        # Step 5: CRITICAL - Apply MobileNetV2 preprocessing
        # ============================================
        img_array = preprocess_input(img_array)
        
        print(f"   Preprocessed shape: {img_array.shape}")
        print(f"   Value range: [{img_array.min():.4f}, {img_array.max():.4f}]")
        
        # ============================================
        # Make prediction
        # ============================================
        predictions = model.predict(img_array, verbose=0)
        
        # Get top prediction
        confidence = float(np.max(predictions[0]))
        disease_index = int(np.argmax(predictions[0]))
        disease = classes[disease_index]
        
        # Get all predictions
        all_predictions = {
            classes[i]: float(predictions[0][i])
            for i in range(len(classes))
        }
        
        # Sort by confidence
        all_predictions = dict(
            sorted(all_predictions.items(),
                   key=lambda x: x[1],
                   reverse=True)
        )
        
        print(f"\n✅ Result:")
        print(f"   Disease: {disease}")
        print(f"   Confidence: {confidence * 100:.2f}%")
        print(f"\n   All predictions:")
        for crop, conf in all_predictions.items():
            print(f"      {crop:20s} {conf*100:6.2f}%")
        
        return {
            'success': True,
            'disease': disease,
            'confidence': round(confidence * 100, 2),
            'all_predictions': {k: round(v * 100, 2) for k, v in all_predictions.items()}
        }
    
    except Exception as e:
        print(f"❌ Error analyzing image: {e}")
        import traceback
        traceback.print_exc()
        
        return {
            'success': False,
            'error': str(e)
        }


def analyze_batch(image_folder, model=None, classes=None):
    """
    Analyze all images in a folder
    
    Args:
        image_folder: Path to folder containing images
        model: TensorFlow model
        classes: Class names
    
    Returns:
        dict: Results for each image
    """
    
    # Load model if not provided
    if model is None or classes is None:
        model, classes = load_model()
        if model is None:
            return {}
    
    results = {}
    
    # Get all image files
    image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp'}
    
    if not os.path.exists(image_folder):
        print(f"❌ Folder not found: {image_folder}")
        return results
    
    image_files = [
        f for f in os.listdir(image_folder)
        if os.path.splitext(f)[1].lower() in image_extensions
    ]
    
    print(f"\n📁 Analyzing {len(image_files)} images from {image_folder}")
    
    for image_file in image_files:
        image_path = os.path.join(image_folder, image_file)
        result = analyze_image(image_path, model, classes)
        results[image_file] = result
    
    return results


# Example usage
if __name__ == "__main__":
    # Load model once
    model, classes = load_model()
    
    if model:
        # Single image analysis
        # result = analyze_image("test_image.jpg", model, classes)
        # print(json.dumps(result, indent=2))
        
        # Batch analysis
        # results = analyze_batch("test_images_folder", model, classes)
        # print(json.dumps(results, indent=2))
        
        print("\n✅ Module ready for use!")
        print("\nUsage:")
        print("  from analyze_image import analyze_image, load_model")
        print("  model, classes = load_model()")
        print("  result = analyze_image('image.jpg', model, classes)")