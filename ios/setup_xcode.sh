#!/bin/bash
set -e

echo "🔍 Checking Xcode installation..."

if [ ! -d "/Applications/Xcode.app" ]; then
    echo "⏳ Xcode is not yet in /Applications/Xcode.app. Please wait for the download/install to complete."
    exit 1
fi

echo "✅ Xcode found at /Applications/Xcode.app"

echo "⚙️ Setting active developer directory to Xcode..."
sudo xcode-select -s /Applications/Xcode.app/Contents/Developer

echo "📜 Accepting Xcode license agreement..."
sudo xcodebuild -license accept 2>/dev/null || true

echo "🚀 Running first-launch setup..."
sudo xcodebuild -runFirstLaunch 2>/dev/null || true

echo "🎉 Xcode is ready!"
echo "📂 Opening ResumeArchitect in Xcode..."
open "$(dirname "$0")/ResumeArchitect/Package.swift"
