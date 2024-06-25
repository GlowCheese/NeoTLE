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

echo ""
echo "Installing dependencies..."
echo "-------------------------------------------"

sleep 0.5
installed=$(pip freeze)
requirements=$(cat requirements.txt)
for module in $requirements; do
    version=${module##*=}
    module_name=${module%%=*}

    if [[ $installed != *"$module"* ]]; then
        echo -e ">>>  \033[1;32mInstalling module $module_name...\033[0m"
        pip install $module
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
    python bot.py
    if [ $? -ne 17 ]; then
        break
    fi
done