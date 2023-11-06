#!/bin/bash

pip install -r requirements.txt

while true; do
    python3 bot.py
    exit_code=$?
    
    if [ $exit_code -ne 17 ]; then
        exit $exit_code
    fi
done
