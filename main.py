import os
import re
import sys
import json
import time
import yaml
import grpc
import hashlib
import logging
import math
import signal
import platform
from apscheduler.schedulers.blocking import BlockingScheduler
from types import SimpleNamespace

from util.logger import Logger
from util.openstick_led import red_on
from util.serverchan import notify_task_failures, sanitize_summary

import proto.activitynew_pb2 as activitynew_pb2
import proto.activitynew_pb2_grpc as activitynew_pb2_grpc
import proto.auth_pb2 as auth_pb2
import proto.auth_pb2_grpc as auth_pb2_grpc
import proto.character_pb2 as character_pb2
import proto.character_pb2_grpc as character_pb2_grpc
import proto.energy_pb2 as energy_pb2
import proto.energy_pb2_grpc as energy_pb2_grpc
import proto.mail_pb2 as mail_pb2
import proto.mail_pb2_grpc as mail_pb2_grpc
import proto.material_pb2 as material_pb2
import proto.material_pb2_grpc as material_pb2_grpc
import proto.param_pb2 as param_pb2
import proto.sign_pb2 as sign_pb2
import proto.sign_pb2_grpc as sign_pb2_grpc
import proto.signin_pb2 as signin_pb2
import proto.signin_pb2_grpc as signin_pb2_grpc
import proto.scalar_pb2 as scalar_pb2
import proto.scalar_pb2_grpc as scalar_pb2_grpc
import proto.store_pb2 as store_pb2
import proto.store_pb2_grpc as store_pb2_grpc
import proto.task_pb2 as task_pb2
import proto.task_pb2_grpc as task_pb2_grpc
import proto.travelv2_pb2 as travelv2_pb2
import proto.travelv2_pb2_grpc as travelv2_pb2_grpc
import proto.work_pb2 as work_pb2
import proto.work_pb2_grpc as work_pb2_grpc

from task.task_travel import task_travel
from task.task_coin_mall import task_coin_mall
from task.task_energy_center import task_energy_center
from task.task_energy_exchange import task_energy_exchange
from task.task_mail_receive import task_mail_receive
from task.task_ordinary_work import task_ordinary_work
from task.task_sign import task_sign
from task.task_task import task_task
from task.task_activity_sign import task_activity_sign
from task.task_update_character_json import task_update_character_json


base_path = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = "config.yaml"

TASK_LABELS = {
    "task_start": "重新执行任务",
    "task_sign": "每日签到",
    "task_energy_exchange": "成长值兑换",
    "task_energy_center": "能源中心",
    "task_ordinary_work": "公会悬赏",
    "task_task": "助手任务",
    "task_mail_receive": "邮件领取",
    "task_coin_mall": "硬币商店",
    "task_activity_sign": "活动签到",
    "task_update_character_json": "更新助手列表",
    "task_travel": "助手出游",
}

# 启动参数设置
if len(sys.argv) == 3:
    device_id = sys.argv[1]
    authorization = sys.argv[2]
else:
    device_id = ""
    authorization = ""

_last_sendkey = ""


def get_default_logger(debug=False):
    log_path = os.path.join(base_path, "log", "main.log")
    if debug:
        return Logger(base_path, log_path, level="debug").logger
    return Logger(
        base_path,
        log_path,
        level="info",
        sfmt="[%(asctime)s][%(levelname)s]:%(message)s",
    ).logger


def extract_sendkey(config):
    if not isinstance(config, dict):
        return ""
    tasks = config.get("Task")
    if not isinstance(tasks, dict):
        return ""
    sign_cfg = tasks.get("Sign")
    if not isinstance(sign_cfg, dict):
        return ""
    raw = sign_cfg.get("serverchan_sendkey")
    if raw is None:
        return ""
    return str(raw).strip()


def read_config(path=CONFIG_FILE):
    with open(path, "r", encoding="utf-8") as config_file:
        data = yaml.safe_load(config_file)
    if not isinstance(data, dict):
        raise ValueError("配置文件格式无效")
    return data


def atomic_write_text(path, content):
    target = os.path.abspath(path)
    parent = os.path.dirname(target) or "."
    tmp_path = os.path.join(parent, f".{os.path.basename(target)}.tmp.{os.getpid()}")
    mode = os.stat(target).st_mode & 0o777 if os.path.exists(target) else None
    try:
        with open(tmp_path, "w", encoding="utf-8", newline="") as tmp_file:
            tmp_file.write(content)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        if mode is not None:
            try:
                os.chmod(tmp_path, mode)
            except OSError:
                pass
        os.replace(tmp_path, target)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def update_authorization_in_yaml(content, new_auth):
    lines = content.splitlines(keepends=True)
    in_basic = False
    replaced = False
    out_lines = []
    for line in lines:
        if not replaced:
            if re.match(r"^Basic\s*:(?:\s*#.*)?\r?\n?$", line):
                in_basic = True
                out_lines.append(line)
                continue
            if in_basic and re.match(r"^[^\s#]", line):
                in_basic = False
            if in_basic:
                match = re.match(
                    r'^([ \t]+authorization\s*:[ \t]*)(?:"[^"]*"|\'[^\']*\'|[^#\r\n]*?)([ \t]*#[^\r\n]*)?(\r?\n?)$',
                    line,
                )
                if match:
                    prefix = match.group(1)
                    if not prefix.endswith((" ", "\t")):
                        prefix = f"{prefix} "
                    comment = match.group(2) or ""
                    ending = match.group(3) or ""
                    out_lines.append(
                        f"{prefix}{json.dumps(new_auth, ensure_ascii=False)}{comment}{ending}"
                    )
                    replaced = True
                    continue
        out_lines.append(line)
    if replaced:
        updated = "".join(out_lines)
        try:
            parsed = yaml.safe_load(updated)
            if (isinstance(parsed, dict)
                    and isinstance(parsed.get("Basic"), dict)
                    and parsed["Basic"].get("authorization") == new_auth):
                return updated
        except yaml.YAMLError:
            pass
    parsed = yaml.safe_load(content)
    parsed["Basic"]["authorization"] = new_auth
    return yaml.safe_dump(parsed, sort_keys=False, allow_unicode=True)


class Client():
    def __init__(self, device_id='', authorization=''):
        self.cfg_file = CONFIG_FILE
        self.host = 'api4.mimikko.cn'
        self.port = '443'
        self.agent = "okhttp/5.0.0-alpha.11"
        self.sdkversion = "4"
        self.is_login = True
        self.ssl_channel = None
        self.auth_config_missing = False
        self.login_error = ""
        self.load_config()
        self.mimikko_version = self.basic.mimikko_version
        self.delay = self.basic.delay
        # 读取ssl证书
        with open(os.path.join(base_path, 'api4_mimikko_cn.cer'), 'rb') as f:
            trusted_certs = f.read()
        credentials = grpc.ssl_channel_credentials(
            root_certificates=trusted_certs)
        # 设置最大消息接收长度16M
        # https://grpc.github.io/grpc/core/group__grpc__arg__keys.html
        MAX_MESSAGE_LENGTH = 16 * 1024 * 1024
        MAX_METADATA_LENGTH = 16 * 1024
        self.ssl_channel = grpc.secure_channel(
            target=self.host + ':' + self.port,
            credentials=credentials,
            options=(
                ('grpc.primary_user_agent', self.agent),
                ('grpc.max_receive_message_length', MAX_MESSAGE_LENGTH),
                ('grpc.max_metadata_size', MAX_METADATA_LENGTH)
            )
        )
        if device_id and authorization:
            self.authorization = authorization
            self.device_id = device_id
        elif self.basic.authorization and self.basic.device_id:
            self.authorization = self.basic.authorization
            self.device_id = self.basic.device_id
        elif not self.basic.authorization and self.basic.device_id:
            self.log.warning("缺少账户信息,authorization,但是有device_id，满足自动登录")
            self.authorization = "Bearer"
            self.device_id = self.basic.device_id
            self.is_login = self.login()
        else:
            self.log.error("缺少账户信息,device_id authorization")
            self.is_login = False
            self.auth_config_missing = True
            self.login_error = "缺少账户信息 device_id 或 authorization"

    def close(self):
        if self.ssl_channel is not None:
            self.ssl_channel.close()
            self.ssl_channel = None

    def load_config(self,):
        global _last_sendkey
        config = read_config(self.cfg_file)
        if not isinstance(config.get('Basic'), dict) or not isinstance(config.get('Task'), dict):
            raise ValueError("配置文件缺少 Basic 或 Task 配置段")
        self.basic = SimpleNamespace(**config['Basic'])
        self.task = SimpleNamespace(**config['Task'])
        self.serverchan_sendkey = extract_sendkey(config)
        _last_sendkey = self.serverchan_sendkey
        self.log = get_default_logger(bool(getattr(self.basic, 'debug', False)))

    def login(self,):
        if self.basic.account:
            self.log.warning("登录状态出错，即将重新登录获取authorization")
            account = self.basic.account
            password = self.basic.password
            password_hash = hashlib.sha256(
                bytes(password, encoding='utf8')).hexdigest()
            res = self.call_api("Auth/Login", defer_error=True, accountType=3,
                                account=account, password=password_hash)
            if res is not None and res.token:
                self.authorization = f"Bearer {res.token}"
                self.log.warning("更新config文件,原文件已备份config_old.yaml")
                with open(self.cfg_file, 'r', encoding='utf-8', newline='') as f:
                    content = f.read()
                atomic_write_text('config_old.yaml', content)
                updated = update_authorization_in_yaml(content, self.authorization)
                atomic_write_text(self.cfg_file, updated)
                self.log.info("登录成功，已更新授权信息")
                self.is_login = True
                self.login_error = ""
            else:
                self.log.error("登录出错，将在下次任务执行时继续尝试登录")
                self.is_login = False
                self.login_error = "自动登录请求失败"
            return self.is_login
        self.log.error("未配置用于自动登录的账号")
        self.is_login = False
        self.login_error = "未配置用于自动登录的账号"
        return False

    def call_api(self, api_url, content_type='application/grpc', *, defer_error=False, expected_aborted=(), **kw):
        url_list = api_url.split('/')
        package_name = url_list[0].lower()
        pb2_ = globals()[f'{package_name}_pb2']
        grpc_ = globals()[f'{package_name}_pb2_grpc']
        stub = grpc_.__dict__[f'{url_list[0]}Stub']
        sub = stub(channel=self.ssl_channel)
        if kw.get("body"):
            body = kw["body"]
            kw['body'] = pb2_.__dict__[f'{url_list[1]}RequestBody'](**body)
        request = f'{url_list[1]}Request'
        time.sleep(self.delay)
        login_text = ["阁下您已在别处登录啦>_<", "请勿重复点击登录按钮", "登录状态失效了( ͡• ͜ʖ ͡• )"]
        for attempt in range(2):
            metadata = [('authorization', self.authorization),
                        ('device-id', self.device_id),
                        ('x-mimikko-version-number', self.mimikko_version),
                        ('sdkversion', self.sdkversion),
                        ('user-agent', self.agent),
                        ("te", "trailers"),
                        ('content-type', content_type)]
            try:
                return sub.__dict__[url_list[1]](
                    pb2_.__dict__[request](**kw),
                    compression=grpc.Compression.Gzip,
                    metadata=metadata)
            except grpc.RpcError as error:
                details = error.details() or ""
                if attempt == 0:
                    if details == "Stream removed":
                        self.log.debug("连接失败,重试中...")
                        continue
                    if api_url != "Auth/Login" and details in login_text and self.login():
                        continue
                if (expected_aborted and error.code() == grpc.StatusCode.ABORTED
                        and any(token in details for token in expected_aborted)):
                    self.log.info("%s 跳过（%s）", api_url, details)
                    return None
                if defer_error:
                    self.log.warning("%s 请求失败：code=%s message=%s", api_url, error.code(), details)
                    return None
                self.log.error("%s 请求失败：code=%s message=%s", api_url, error.code(), details)
                raise


def camel_to_snake(camel):
    underscore = re.sub('([A-Z])', r'_\1', camel).lower()
    return underscore[1:] if underscore.startswith("_") else underscore


class TaskLogger(logging.LoggerAdapter):
    def __init__(self, logger, extra=None):
        super().__init__(logger, extra or {})
        self.failed = False
        self.first_error = ""

    def log(self, level, msg, *args, **kwargs):
        if level >= logging.ERROR:
            self.failed = True
            if not self.first_error:
                try:
                    rendered = str(msg) % args if args else str(msg)
                except Exception:
                    rendered = str(msg)
                self.first_error = sanitize_summary(rendered)
        kwargs.setdefault("stacklevel", 2)
        super().log(level, msg, *args, **kwargs)


def run_task(task_name, client, failures, failure_details):
    log = client.log
    task_log = TaskLogger(log, {})
    client.log = task_log
    try:
        return globals()[task_name](client=client)
    finally:
        client.log = log
        if task_log.failed:
            label = TASK_LABELS.get(task_name, "后续任务")
            failures.append(label)
            if task_log.first_error and label not in failure_details:
                failure_details[label] = task_log.first_error


def task_start(device_id="", authorization="", client=None):
    owns_client = client is None
    if owns_client:
        try:
            client = Client(device_id, authorization)
        except Exception as error:
            log = get_default_logger()
            log.error("初始化配置或客户端失败：%s", error)
            if _last_sendkey:
                notify_task_failures(
                    _last_sendkey,
                    ["配置文件"],
                    log,
                    {"配置文件": f"{type(error).__name__}: {error}"},
                )
            return
    log = client.log
    sendkey = client.serverchan_sendkey
    failures = []
    failure_details = {}
    try:
        log.info("脚本执行中....")
        run_tasks(client, device_id, authorization, failures, failure_details)
        log.info("脚本执行结束....")
        if sendkey and failures:
            notify_task_failures(sendkey, failures, log, failure_details)
    finally:
        if owns_client and client is not None:
            client.close()


def run_tasks(client, device_id, authorization, failures, failure_details, depth=0):
    if not client.is_login:
        label = "登录配置" if getattr(client, "auth_config_missing", False) else "登录"
        failures.append(label)
        detail = getattr(client, "login_error", "") or (
            "缺少账户信息 device_id 或 authorization" if label == "登录配置" else "登录状态无效"
        )
        failure_details.setdefault(label, detail)
        return
    log = client.log
    for task_name in vars(client.task):
        task = 'task_' + camel_to_snake(task_name)
        try:
            task_cfg = getattr(client.task, task_name)
            if not isinstance(task_cfg, dict) or not task_cfg.get('enable'):
                continue
            next_task = run_task(task, client, failures, failure_details)
            if next_task is None:
                continue
            if not isinstance(next_task, str) or not callable(globals().get(next_task)):
                raise ValueError("无法识别的后续任务设置")
            task = next_task
            next_client = Client(device_id, authorization)
            try:
                if not next_client.is_login:
                    label = "登录配置" if getattr(next_client, "auth_config_missing", False) else "登录"
                    failures.append(label)
                    detail = getattr(next_client, "login_error", "") or (
                        "缺少账户信息 device_id 或 authorization" if label == "登录配置" else "登录状态无效"
                    )
                    failure_details.setdefault(label, detail)
                    return
                if next_task == "task_start":
                    if depth >= 3:
                        log.warning("后续任务重入次数达到上限，停止重入")
                        continue
                    run_tasks(next_client, device_id, authorization, failures, failure_details, depth + 1)
                else:
                    run_task(next_task, next_client, failures, failure_details)
            finally:
                next_client.close()
        except grpc.RpcError:
            label = TASK_LABELS.get(task, "后续任务")
            if label not in failures:
                failures.append(label)
            err_openstick(log)
        except Exception as error:
            label = TASK_LABELS.get(task, "后续任务")
            log.error("%s:%s", task, error)
            failures.append(label)
            failure_details.setdefault(label, sanitize_summary(f"{type(error).__name__}: {error}"))
            err_openstick(log)


def err_openstick(log):
    os_name = platform.platform()
    if os_name == "Linux-5.15.0-handsomekernel+-aarch64-with-glibc2.29":
        log.info("Openstick系统，红灯亮起")
        red_on()


def scheduler_settings(basic):
    mode = basic['scheduler_mode']
    interval = basic['scheduler_interval']
    if not isinstance(mode, bool):
        raise ValueError("scheduler_mode 必须为布尔值")
    if type(interval) not in (int, float) or not math.isfinite(interval) or interval <= 0:
        raise ValueError("scheduler_interval 必须为正数")
    return mode, interval


def start_scheduler(initial_settings, log, task_args, reload_config, initial_invalid=False):
    scheduler = BlockingScheduler()
    settings = initial_settings
    invalid_settings = initial_invalid

    def apply_schedule(mode, hours):
        if mode:
            scheduler.add_job(
                task_start, 'interval', id='task_start', hours=hours,
                args=task_args, replace_existing=True,
                coalesce=True, max_instances=1, misfire_grace_time=300,
            )
            log.info("脚本定时循环间隔：%s 小时", hours)
        else:
            if scheduler.get_job('task_start') is not None:
                scheduler.pause_job('task_start')
            log.info("脚本定时循环已暂停")

    def refresh_schedule():
        global _last_sendkey
        nonlocal settings, invalid_settings
        try:
            cfg = read_config()
            _last_sendkey = extract_sendkey(cfg)
            basic = cfg.get('Basic')
            if not isinstance(basic, dict):
                raise ValueError("缺少 Basic 配置段")
            new_settings = scheduler_settings(basic)
        except (OSError, yaml.YAMLError, TypeError, KeyError, ValueError):
            if not invalid_settings:
                log.warning("无法读取定时配置，保留上次有效的定时设置")
                invalid_settings = True
            return
        invalid_settings = False
        if new_settings != settings:
            apply_schedule(*new_settings)
            settings = new_settings

    apply_schedule(*settings)
    if reload_config:
        scheduler.add_job(
            refresh_schedule, 'interval', seconds=5,
            coalesce=True, max_instances=1, misfire_grace_time=5,
        )

    def handle_stop(signum, frame):
        log.info("收到退出信号，停止定时循环")
        if scheduler.running:
            scheduler.shutdown(wait=False)

    prev_term = signal.getsignal(signal.SIGTERM)
    prev_int = signal.getsignal(signal.SIGINT)
    signal.signal(signal.SIGTERM, handle_stop)
    signal.signal(signal.SIGINT, handle_stop)
    try:
        scheduler.start()
    finally:
        signal.signal(signal.SIGTERM, prev_term)
        signal.signal(signal.SIGINT, prev_int)


def main(device_id, authorization):
    reload_config = os.environ.get('MIMIKKO_RELOAD_CONFIG') == '1'
    client = None
    log = None
    initial_settings = (False, 1)
    settings_valid = False
    try:
        client = Client(device_id, authorization)
        log = client.log
        try:
            initial_settings = scheduler_settings(vars(client.basic))
            settings_valid = True
        except (KeyError, TypeError, ValueError) as error:
            log.error("定时配置无效：%s", error)
            if not reload_config:
                raise
        task_start(device_id, authorization, client=client)
    except Exception as error:
        if not reload_config:
            raise
        log = log or get_default_logger()
        log.error("启动初始化失败，等待配置修复：%s", error)
        if _last_sendkey:
            notify_task_failures(
                _last_sendkey,
                ["配置文件"],
                log,
                {"配置文件": f"{type(error).__name__}: {error}"},
            )
    finally:
        if client is not None:
            client.close()
            client = None
    if initial_settings[0] or reload_config:
        start_scheduler(
            initial_settings,
            log or get_default_logger(),
            (device_id, authorization),
            reload_config,
            initial_invalid=not settings_valid,
        )


if __name__ == '__main__':
    main(device_id, authorization)
