import traceback
from typing import Callable, List

from syslogger import syslogger

_callbacks:List[Callable[[], None]] = [] # Called before exit

def add(callback: Callable[[], None]):
    _callbacks.append(callback)

def clean():
    while _callbacks:
        cbk = _callbacks.pop(len(_callbacks)-1)
        try:
            cbk()
        except:
            syslogger.exception(f"Error on clean")
