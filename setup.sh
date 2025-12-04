#!/bin/bash
# Setup script for Bug Trend Analysis RAG Assistant

set -e

echo "=========================================="
echo "Bug Trend Analysis RAG Assistant Setup"
echo "=========================================="
echo ""

# Check Python version
python_version=$(python3 --version 2>&1 | cut -d' ' -f2 | cut -d'.' -f1,2)
echo "Python version: $python_version"

# Create virtual environment
echo ""
echo "Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate

# Upgrade pip
echo ""
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install -r requirements.txt

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo ""
    echo "Creating .env file..."
    cp .env.example .env
fi

# Create data directory
mkdir -p data

# Check Ollama
echo ""
echo "=========================================="
echo "Checking Ollama..."
echo "=========================================="

if command -v ollama &> /dev/null; then
    echo "Ollama is installed"

    # Check if llama3.2 is available
    if ollama list | grep -q "llama3.2"; then
        echo "llama3.2 model is available"
    else
        echo ""
        echo "llama3.2 model not found. To download it, run:"
        echo "  ollama pull llama3.2"
    fi
else
    echo "Ollama is not installed"
    echo ""
    echo "To install Ollama, visit: https://ollama.ai"
    echo "After installation, run: ollama pull llama3.2"
fi

echo ""
echo "=========================================="
echo "Setup complete!"
echo "=========================================="
echo ""
echo "To run the application:"
echo "  1. Activate the virtual environment:"
echo "     source venv/bin/activate"
echo ""
echo "  2. Make sure Ollama is running:"
echo "     ollama serve"
echo ""
echo "  3. Start the application:"
echo "     streamlit run src/app.py"
echo ""
echo "  Or simply run:"
echo "     python main.py"
echo ""
