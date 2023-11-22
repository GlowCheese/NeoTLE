#!/bin/bash

sudo echo ""
if [ $? -ne 0 ]; then
    exit 1
fi

function custom_echo() {
    tabstop=$1
    cols=$(tput cols)
    paste <(echo -e "$2" | fold -sw$((tabstop-1))) <(echo -e "$3" | fold -sw$((cols-tabstop-1))) | expand -t$tabstop
}


echo "Checking for required tools..."
echo "-------------------------------------------"

if ! command -v python3.11 &> /dev/null; then
    echo -e ">>>  \033[1;32mInstalling Python 3.11...\033[0m"
    sudo apt-get install software-properties-common -y
    sudo add-apt-repository ppa:deadsnakes/ppa -y > /dev/null 2>&1
    sudo apt-get update -y
    sudo apt-get install python3.11 -y
    sudo apt install python3.11-dev -y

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
else
    version=$(python3.11 --version | cut -d ' ' -f 2)
    custom_echo 35 ">>>  \033[1;32mPython" "$version\033[0m"
fi

export PATH=$HOME/.local/bin:$PATH
if ! command -v pip3.11 &> /dev/null; then
    echo -e ">>>  \033[1;32mInstalling pip...\033[0m"
    curl https://bootstrap.pypa.io/get-pip.py -o get-pip.py
    /usr/bin/python3.11 get-pip.py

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

    rm -f get-pip.py
else
    version=$(pip3.11 --version | cut -d ' ' -f 2)
    custom_echo 35 ">>>  \033[1;32mpip" "$version\033[0m"
fi

echo ""
echo "Installing dependencies..."
echo "-------------------------------------------"

sleep 0.5
installed=$(pip3.11 freeze)
requirements=$(cat requirements.txt)
for module in $requirements; do
    version=${module##*=}
    module_name=${module%%=*}

    if [[ $installed != *"$module"* ]]; then
        echo -e ">>>  \033[1;32mInstalling module $module_name...\033[0m"
        pip3.11 install $module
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

    custom_echo 35 ">>>  \033[1;32m$module_name" "$version\033[0m"
done

sleep 0.5
echo ""
echo "Starting bot..."
echo "-------------------------------------------"

restart=false
while true; do
    if $restart; then
        echo ""
        echo -e "\033[0mRestarting bot..."
        echo "-------------------------------------------"
    fi
    restart=true
    python3.11 bot.py
    if [ $? -ne 17 ]; then
        break
    fi
done