import time


class Timer:
    """ Wall-clock timer (time.perf_counter), started when created """
    current = 0

    def __init__(self):
        self.current = time.perf_counter()

    def start(self):
        """ Restart the timer """
        self.current = time.perf_counter()

    def reset(self):
        """ Restart the timer (same as start) """
        self.current = time.perf_counter()

    def elapsed(self):
        """ Return the elapsed time

            :return: seconds since the timer was created or last restarted
            :rtype: float
        """
        return time.perf_counter() - self.current

    def print_elapsed(self, msg=""):
        """ Print msg followed by the elapsed seconds

            :param msg: text printed before the elapsed seconds
            :type msg: str
        """
        print(msg, (time.perf_counter() - self.current))
