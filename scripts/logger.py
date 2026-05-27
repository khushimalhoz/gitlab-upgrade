from datetime import datetime
from colorama import Fore, Style, init

init(autoreset=True)

class Logger:

    def __init__(self, log_file):

        self.log_file = log_file

    def _write(self, level, message, color):

        timestamp = datetime.now().strftime(
            '%Y-%m-%d %H:%M:%S'
        )

        line = f'[{timestamp}] [{level}] {message}'

        print(color + line + Style.RESET_ALL)

        with open(self.log_file, 'a') as f:
            f.write(line + '\n')

    def info(self, message):

        self._write(
            'INFO',
            message,
            Fore.CYAN
        )

    def success(self, message):

        self._write(
            'SUCCESS',
            message,
            Fore.GREEN
        )

    def warning(self, message):

        self._write(
            'WARNING',
            message,
            Fore.YELLOW
        )

    def error(self, message):

        self._write(
            'ERROR',
            message,
            Fore.RED
        )

    def separator(self, title=''):

        line = '=' * 70

        self.info(line)

        if title:

            self.info(title)

            self.info(line)