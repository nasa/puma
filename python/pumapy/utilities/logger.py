import datetime
import itertools
import os
import pumapy


def print_warning(warning_text):
    print(Colors.WARNING + "WARNING: " + warning_text + Colors.ENDC)


# Log filenames carry a 1 s timestamp: the pid + this counter suffix keep
# concurrent Workspaces from sharing a path.
_LOG_SEQ = itertools.count()


class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'


class Logger:
    def __init__(self):
        self.log = ""
        self.location = pumapy.settings['log_location']
        if not self.location:  # None, False or "" turns logging off
            self.location = ""
            return

        try:
            os.makedirs(self.location, exist_ok=True)
        except OSError:
            # location "" disables logging (write_log's no-op check)
            self.location = ""
            print_warning("Invalid log location. No log will be generated")
            return

        now = datetime.datetime.now()
        # absolute: a later os.chdir must not move the log
        self.location = os.path.join(
            os.path.abspath(self.location),
            "pumapy_log_" + now.strftime("%Y-%m-%d_%H;%M;%S")
            + "_p{0}_{1}".format(os.getpid(), next(_LOG_SEQ)) + ".txt")

    def log_section(self, name):
        self.log += "\n---------------------------- \n" + str(name) + "\n---------------------------- \n"

    def log_line(self, val):
        self.log += str(val) + "\n"

    def log_item(self, val):
        self.log += str(val) + " "

    def new_line(self):
        self.log += "\n"

    def log_bool(self, var_name, val):
        if val:
            self.log_line(str(var_name) + ": True")
        else:
            self.log_line(str(var_name) + ": False")

    def log_value(self, var_name, val):
        self.log_line(str(var_name) + ": " + str(val))

    @staticmethod
    def print_error(error_text):
        print(Colors.WARNING + "ERROR: " + error_text + Colors.ENDC)
        raise Exception("pumapy ERROR: " + error_text)

    def write_log(self):
        if self.location == "":
            return

        try:
            with open(self.location, "w") as txt_file:
                txt_file.write(self.log)
        except OSError:  # an unwritable log never fails the logged operation
            self.location = ""
            print_warning("Invalid log location. No log will be generated")
