#!/bin/bash


function custom_echo() {
    tabstop=$1
    cols=$(tput cols)
    paste <(echo -e "$2" | fold -sw$((tabstop-1))) <(echo -e "$3" | fold -sw$((cols-tabstop-1))) | expand -t$tabstop
}

sudo echo "Checking for required tools..."
echo "-------------------------------------------"


# Check if Python3 is installed
echo "Python"
tput cuu1
if ! command -v python3 &> /dev/null; then
    sudo apt-get install software-properties-common -y > /dev/null 2>&1
    sudo add-apt-repository ppa:deadsnakes/ppa -y > /dev/null 2>&1
    sudo apt-get update -y > /dev/null 2>&1
    sudo apt-get install python3.13 -y > /dev/null 2>&1

    code=$?
    if [ $code -ne 0 ]; then
        custom_echo 30 "Python" "\033[1;31mFAILURE\033[0m"
        echo ""
        echo "-------------------------------------------"
        custom_echo 20 "\033[1;31mERROR\033[0m:" "Failed to install Python!"
        echo "Please try to install it manually and run this script again."
        echo "-------------------------------------------"
        exit $code
    fi
fi

custom_echo 30 "Python" "\033[1;32m$(python3 --version | cut -d ' ' -f 2)\033[0m"

# Check if pip is installed
echo "pip"
tput cuu1
if ! command -v pip &> /dev/null; then
    sudo apt update -y > /dev/null 2>&1
    sudo apt install python3-venv python3-pip -y > /dev/null 2>&1

    code=$?
    if [ $code -ne 0 ]; then
        custom_echo 30 "pip" "\033[1;31mFAILURE\033[0m"
        echo ""
        echo "-------------------------------------------"
        custom_echo 20 "\033[1;31mERROR\033[0m:" "Failed to install pip!"
        echo "Please try to install it manually and run this script again."
        echo "-------------------------------------------"
        exit $code
    fi
fi
python3 -m pip install --upgrade pip > /dev/null 2>&1
custom_echo 30 "pip" "\033[1;32m$(pip --version | cut -d ' ' -f 2)\033[0m"

echo ""
echo "Installing dependencies..."
echo "-------------------------------------------"

sleep 0.5
installed=$(pip freeze)
requirements=$(cat requirements.txt)
for module in $requirements; do
    version=${module##*=}
    module_name=${module%%=*}
    echo $module_name
    tput cuu1

    if [[ $installed != *"$module"* ]]; then
        pip install $module > /dev/null 2>&1
        code=$?
        if [ $code -ne 0 ]; then
            custom_echo 30 "$module_name" "\033[1;31mFAILURE\033[0m"
            echo ""
            echo "-------------------------------------------"
            custom_echo 20 "\033[1;31mERROR\033[0m:" "Failed to install requirements!"
            echo "-------------------------------------------"
            exit $code
        fi
    fi

    custom_echo 30 "$module_name" "\033[1;32m$version\033[0m"
done


if [ ! -f credentials.json ]; then
    echo ""
    echo "-------------------------------------------"
    custom_echo 20 "\033[1;31mERROR\033[0m:" "credentials.json not found!"
    custom_echo 20 "\033[1;34mTODO\033[0m:" "This error needs an instruction."
    echo "-------------------------------------------"
    exit 1
fi


sleep 0.5
echo ""
echo "Starting bot..."
echo "-------------------------------------------"

restart=false
while true; do
    if $restart; then
        echo ""
        echo "Restarting bot..."
        echo "-------------------------------------------"
    fi
    python3 bot.py
    restart=true
    if [ $? -ne 17 ]; then
        break
    fi
done