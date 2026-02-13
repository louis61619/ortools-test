import sys
print(sys.path)

import lib.aaa
print(lib.aaa.main())

from lib.printer import NursesPartialSolutionPrinter
print(NursesPartialSolutionPrinter)