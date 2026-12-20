"""wiz-hack command line: drive Philips WiZ bulbs over raw UDP, no app, no cloud.

    python main.py discover               find every bulb on your WiFi
    python main.py status <ip>            read a bulb's state
    python main.py on <ip>                turn it on
    python main.py off <ip>               turn it off
    python main.py color <ip> <r> <g> <b> set a colour (0-255 each)
"""

from wiz_control import main

if __name__ == "__main__":
    main()
