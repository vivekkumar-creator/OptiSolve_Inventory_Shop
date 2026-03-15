"""
Startup script for OptiSolve
Installs dependencies and starts the application
"""

import subprocess
import sys
import os

def check_python_version():
    """Check if Python version is compatible"""
    if sys.version_info < (3, 8):
        print("❌ Python 3.8 or higher is required")
        print(f"Current version: {sys.version}")
        sys.exit(1)
    print(f"✅ Python version: {sys.version.split()[0]}")

def install_dependencies():
    """Install required packages"""
    print("\n📦 Installing dependencies...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ Dependencies installed successfully")
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        sys.exit(1)

def start_application():
    """Start the Flask application"""
    print("\n🚀 Starting OptiSolve application...")
    print("=" * 60)
    print("OptiSolve - Inventory Optimization Platform")
    print("=" * 60)
    print("\n📍 Server will start at: http://localhost:5000")
    print("📍 Press Ctrl+C to stop the server\n")
    
    try:
        # Change to backend directory and run app
        subprocess.call([sys.executable, "backend/app.py"])
    except KeyboardInterrupt:
        print("\n\n👋 Shutting down OptiSolve...")
        print("Thank you for using OptiSolve!")

def main():
    """Main startup function"""
    print("=" * 60)
    print("OptiSolve - Setup & Startup")
    print("=" * 60)
    
    # Check Python version
    check_python_version()
    
    # Ask if user wants to install dependencies
    response = input("\n📦 Install/Update dependencies? (y/n): ").lower()
    if response == 'y':
        install_dependencies()
    
    # Start application
    input("\n✨ Press Enter to start the application...")
    start_application()

if __name__ == "__main__":
    main()
