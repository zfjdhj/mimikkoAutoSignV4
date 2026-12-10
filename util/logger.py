import logging
from logging import handlers
import datetime
import pytz
import os


class Logger(object):
    level_relations = {
        "debug": logging.DEBUG,
        "info": logging.INFO,
        "warning": logging.WARNING,
        "error": logging.ERROR,
    }  # 日志级别关系映射

    def beijing(sec, what):
        beijing_time = datetime.datetime.now(tz=pytz.timezone("PRC"))
        return beijing_time.timetuple()

    def __init__(
        self,
        base_path,
        filename,
        level="info",
        when="MIDNIGHT",
        interval=1,
        backCount=30,
        fmt="[%(asctime)s][%(filename)s:%(lineno)d][%(levelname)s]:%(message)s",
        sfmt="[%(asctime)s][%(module)s:%(lineno)d][%(levelname)s]:%(message)s",
        screen=True
    ):
        dir = os.path.dirname(os.path.abspath(filename))
        if not os.path.exists(dir):
            print(f'创建日志目录：{dir}')
            os.makedirs(dir, exist_ok=True)
        target_file = os.path.abspath(filename)
        self.logger = logging.getLogger(target_file)
        self.logger.propagate = False

        # 设置时间格式
        logging.Formatter.converter = self.beijing
        self.logger.setLevel(self.level_relations[level])  # 设置日志级别

        single_format_str = logging.Formatter(sfmt, '%Y%m%d-%H:%M:%S')  # 设置屏幕上显示的格式
        format_str = logging.Formatter(fmt, '%Y%m%d-%H:%M:%S')  # 设置日志格式

        existing = list(self.logger.handlers)
        stream_handlers = [h for h in existing if type(h) is logging.StreamHandler]
        if when:
            file_handlers = [
                h for h in existing
                if isinstance(h, handlers.TimedRotatingFileHandler)
                and os.path.abspath(getattr(h, 'baseFilename', '')) == target_file
            ]
        else:
            file_handlers = [
                h for h in existing
                if isinstance(h, logging.FileHandler)
                and not isinstance(h, handlers.TimedRotatingFileHandler)
                and os.path.abspath(getattr(h, 'baseFilename', '')) == target_file
            ]
        valid_file = (
            len(file_handlers) == 1
            and (getattr(file_handlers[0], 'stream', None) is None or not file_handlers[0].stream.closed)
        )
        if valid_file and len(stream_handlers) == (1 if screen else 0) and len(existing) == len(file_handlers) + len(stream_handlers):
            if stream_handlers:
                stream_handlers[0].setFormatter(single_format_str)
            file_handlers[0].setFormatter(format_str)
            return

        # screen
        if screen:
            sh = logging.StreamHandler()  # 往屏幕上输出
            sh.setFormatter(single_format_str)
            self.logger.addHandler(sh)
        # file
        if when:
            fh = handlers.TimedRotatingFileHandler(
                filename=target_file, when=when, interval=interval, backupCount=backCount, encoding="utf-8"
            )
        else:
            fh = logging.FileHandler(filename=target_file, encoding="utf-8")
        fh.setFormatter(format_str)
        self.logger.addHandler(fh)

        # 关闭并移除旧的 handler，避免未关闭文件句柄
        for h in existing:
            self.logger.removeHandler(h)
            try:
                h.flush()
            except Exception:
                pass
            try:
                h.close()
            except Exception:
                pass
