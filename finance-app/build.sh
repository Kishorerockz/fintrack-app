#!/bin/bash

echo "Installing frontend dependencies..."
npm install

echo "Building frontend..."
npm run build

echo "Copying frontend build to static folder..."
rm -rf static
cp -r dist static

echo "Installing Python dependencies..."
pip install -r requirements.txt

echo "Running database migrations..."
python migrate_db.py

echo "Build complete!"
