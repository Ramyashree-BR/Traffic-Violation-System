from ultralytics import YOLO
import os

def train_vehicle_classifier():
    # Load a pretrained YOLOv8 model
    model = YOLO('yolov8n.pt')  # Using nano model for faster training

    # Train the model
    results = model.train(
        data='V T C/data.yaml',
        epochs=50,  # Adjust based on dataset size
        imgsz=640,
        batch=8,  # Small batch size for limited dataset
        name='vehicle_classifier',
        project='Weights',
        exist_ok=True,
        patience=10,  # Early stopping
        save=True,
        save_period=10,
        cache=False,
        device='cpu'  # Use CPU since we might not have GPU
    )

    # Save the trained model
    model.save('Weights/vehicle_classifier.pt')

    print("Training completed!")
    print(f"Best model saved to: {results.save_dir}/weights/best.pt")
    print(f"Model also saved as: Weights/vehicle_classifier.pt")

    return model

if __name__ == "__main__":
    print("Starting vehicle type classification training...")
    trained_model = train_vehicle_classifier()
    print("Training script completed!")