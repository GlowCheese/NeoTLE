#!/bin/bash

echo ""
echo "Installing requirements..."
echo "-------------------------------------------"


function custom_echo() {
    tabstop=$1
    cols=$(tput cols)
    paste <(echo -e "$2" | fold -sw$((tabstop-1))) <(echo -e "$3" | fold -sw$((cols-tabstop-1))) | expand -t$tabstop
}


sleep 0.5
installed=$(pip freeze)
requirements=$(cat requirements.txt)
for module in $requirements; do
    version=${module##*=}
    module_name=${module%%=*}
    echo $module_name
    tput cuu1

    success=true
    if [[ $installed != *"$module"* ]]; then
        pip install $module > /dev/null 2>&1
        if [ $? -ne 0 ]; then
            custom_echo 30 "$module_name" "\033[1;31mFAILURE\033[0m"
            success=false
        fi
    fi

    # if not success
    if ! $success; then
        echo ""
        echo "-------------------------------------------"
        custom_echo 20 "\033[1;31mERROR\033[0m:" "Failed to install requirements!"
        echo "-------------------------------------------"
        exit 1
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