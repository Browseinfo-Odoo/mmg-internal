# -*- coding: utf-8 -*-

try:
    import sys
    sys.setrecursionlimit(1200) # avoid RecursionError on SELF_READABLE_FIELDS - Task #20672
except:
    pass

from . import models
