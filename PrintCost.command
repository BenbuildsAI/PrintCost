#!/bin/zsh
cd -- "${0:A:h}" || exit 1
if [[ -x .venv/bin/python ]]; then
  .venv/bin/python print_cost.py
else
  python3 print_cost.py
fi
printf '\nPress Enter to close...'
read -r
