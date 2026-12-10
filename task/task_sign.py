from datetime import datetime

from util.serverchan import BEIJING, notify_sign_once


def task_sign(client):
    # 任务：每日签到
    if not client.is_login:
        return
    log = client.log
    character_code = client.task.EnergyExchange["character_code"]
    sendkey = client.serverchan_sendkey
    sign_date = datetime.now(BEIJING).date()
    log.info("「签到」任务执行中...")
    # 1.获取签到信息
    sign_info = client.call_api("Sign/GetUserSignStatus")
    if sign_info is None:
        raise RuntimeError("无法查询签到状态")
    res = "当前累计签到{}天, 今日{}签到".format(
        sign_info.continuousSign,
        '已' if sign_info.todaySign else '未'
    )
    log.info(res)
    if not sign_info.todaySign:
        # 2.签到
        log.info("今日还未签到，签到中...")
        sign_result = client.call_api(
            "Sign/Sign", characterCode=character_code, defer_error=bool(sendkey))
        if sendkey:
            sign_info = client.call_api("Sign/GetUserSignStatus", defer_error=True)
            verify_date = datetime.now(BEIJING).date()
            if verify_date != sign_date and sign_info is not None and not sign_info.todaySign:
                client.call_api("Sign/Sign", characterCode=character_code, defer_error=True)
                sign_info = client.call_api("Sign/GetUserSignStatus", defer_error=True)
            sign_date = verify_date
        elif sign_result is not None and not sign_result.isSuccess:
            log.error("「签到」接口返回签到失败")
    if sendkey:
        if sign_info is not None and sign_info.todaySign:
            notify_sign_once(sendkey, sign_date, sign_info.continuousSign, log)
        else:
            log.error("「签到」暂未确认今日已签到")
