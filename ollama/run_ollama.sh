#!/bin/sh
# Remove set -e - we want to KEEP RUNNING even if model create fails

echo "Starting Ollama server..."

# Start server AND CAPTURE PID
ollama serve &
SERVER_PID=$!
echo "Server PID: $SERVER_PID"

# Give server time to bind port
sleep 15

# Optional: Create model (failsafe - doesn't kill container)
if [ -z "$LLM_NAME" ]; then
  echo "Warning: LLM_NAME not set, skipping model creation"
else
  echo "Creating model '$LLM_NAME'..."
  cd /model_files || echo "Failed to cd /model_files"
  
  if ! ollama show "$LLM_NAME" >/dev/null 2>&1; then
    ollama create "$LLM_NAME" -f Modelfile || echo "Model creation failed (continuing...)"
  else
    echo "Model '$LLM_NAME' exists"
  fi
fi

echo "Model setup complete. Keeping server alive FOREVER..."
# CRITICAL: Wait for the ACTUAL server PID
wait $SERVER_PID