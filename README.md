# mimikkoAutoSignV4  
用于兽耳桌面相关V4接口测试  
不要到处宣传 偷偷用就行了 应该不会封号吧
## 使用
1. 抓包软件获取登录时的`device-id`,`authorization`  
2. 修改`config.yaml`相关设置  
    当前已支持功能  
    |Task|功能|参数|说明|
    |-|-|-|-|
    |Sign|每日签到|`character_code`见下表|日常签到，希望不要断连签|
    |EnergyExchange|成长值兑换|`character_code`见下表|包含助手升级以及领取奖励|
    |EnergyCenter|能源中心|-|默认硬币换电力|  
    |OrdinaryWork|工会悬赏任务|`work_characters`见下表|电力换硬币，积累公会等级|  
    |Task|助手任务|`task_characters`见下表|完成任务获得成长值|
    |MailReceive|邮件领取|-|邮件奖励一键领取|
    |CoinMall|硬币商店|-|硬币换取每周刷新|
    |ActivitySign|活动签到|-|活动签到|
    |UpdateCharacterJson|助手更新|-|更新`助手列表.json`，务必启用|
    |Travel|助手出游|`travel_characters`见下表|旅行收集纪念品|
    
    
    | 助手名称 | code |
    | - | - |
    | 诺诺纳 | character_nonona | 
    | 优莉卡 | character_ulrica | 
    | 梦梦奈 | character_momona | 
    | 琉璃 | character_ruri | 
    | 爱莉安娜 | character_ariana | 
    | 阿尔法零 | character_alpha0 | 
    | 卡斯塔莉娅 | character_kasutaria | 
    | 卡斯塔莉莉 | character_castariri | 
    | 奈姆利 | character_nemuri | 
    | 胡桃 | character_kurumi | 
    | 羲和 | character_giwa |         
    | 摩耶 | character_maya | 
    | 苏纳 | character_suna | 
    | 米璐库 | character_miruku |         
    | 米露可 | character_miruku2 | 
    | 食蜂操祈 | character_shokuhou_misaki | 
    | 御坂妹妹 | character_sisters | 
    | 中野一花 | character_nakanoichika | 
    | 中野二乃 | character_nakanonino | 
    | 中野三玖 | character_nakanomiku | 
    | 中野四叶 | character_nakanoyotsuba | 
    | 中野五月 | character_nakanoitsuki | 
    | 御坂美琴 | character_misakamikoto | 
    | 白井黑子 | character_shiraikuroko | 
    | 托尔 | character_tooru | 
    | 康娜 | character_kanna | 
    | 阿波连玲奈 | character_reina | 
    | 环古达 | character_tamakikotatsu | 
    | 爱丽丝 | character_alice | 
    | 泠鸢 | character_yousa | 
    | 梅莉 | character_melly |
    | 衿 | character_eri |
    | 逢坂大河 | character_aisaka_taiga |
    | 薇尔莉特 | character_violet |
    | 可洛蒂娅 | character_gurodia |
    | 清 | character_kiyo |
    | 一之濑千鹤 | character_mizuhara_chizuru |
    | 更科瑠夏 | character_sarashina_ruka |
    | 樱泽墨 | character_sakurasawa_sumi |
    | 七海麻美 | character_asami_nanami |

    |物品|material_code|
    | :- | :- |
    |补签卡|`_supplementary_signature_card`|
    |工作刷新券|`_work_refresh_ticket`|
    |电力充能券|`energy_speedup_ticket`|
    |硬币兑换九周年限时时光旅票|`coin_to_travel_time_invitation_time_limit_9th`|
    |硬币兑换九周年限时能源罐|`coin_to_energy_pack_s_9th`|
    |硬币兑换九周年限时硬币包小|`coin_to_coin_pack_s_9th`|

    |可支持操作|then_do_task|
    | :- | :- |
    |从头开始执行一遍|task_start|
    |每日签到|task_sign|
    |成长值兑换|task_energy_exchange|
    |能源中心|task_energy_center|
    |工会悬赏任务|task_ordinary_work|
    |助手任务|task_task|
    |邮件领取|task_mail_receive|
    |硬币商店|task_coin_mall|
    |活动签到|task_activity_sign|
    |助手更新|task_update_character_json|
    |助手出游|task_travel|
    
    
3. ```python main.py```

## 使用 Docker 部署

如果你考虑把程序放在Docker里面运行，可以参考本节进行配置。

### 1. 准备配置文件

下载并解压本项目文件，在项目目录里新建 `mimikko-autosign` 文件夹，把 `config_example.yaml` 复制进去，并改名为 `config.yaml`。

打开 `mimikko-autosign/config.yaml`，在 `Basic` 下填写 `device_id` 和 `authorization`。将 `scheduler_mode`（脚本循环模式） 保持为 `True` 即可定时运行。如果需要 Server酱 推送时，在` serverchan_sendkey` 项填写你的 Server酱 Max KEY(以`scx-`开头的key），其余配置项参考第2节的`修改config.yaml相关设置`进行配置。

### 2. 构建并启动

在项目根目录里，按系统选择下面一组命令运行。命令的作用是构建镜像并启动签到程序。

**Windows（PowerShell）**

```powershell
docker build -t mimikko-autosign:local .
$dataDir = (Resolve-Path -LiteralPath mimikko-autosign).Path
docker run -d --name mimikko-autosign --init --restart unless-stopped `
  --log-opt max-size=3m --log-opt max-file=1 `
  --mount "type=bind,source=$dataDir,target=/data" mimikko-autosign:local
```

**macOS 或 Linux（终端）**

```sh
docker build -t mimikko-autosign:local .
docker run -d --name mimikko-autosign \
  --init --restart unless-stopped \
  --log-opt max-size=3m --log-opt max-file=1 \
  --user "$(id -u):$(id -g)" \
  --mount "type=bind,source=$(pwd)/mimikko-autosign,target=/data" \
  mimikko-autosign:local
```

Linux 上如果提示权限不足，可以在 `docker` 前加 `sudo`。

### 3. 查看日志和修改配置

要查看签到结果，可以打开 `mimikko-autosign/log/main.log`，或运行 `docker logs --tail 30 mimikko-autosign` 查看最近 30 行日志。

直接修改宿主机上的 `mimikko-autosign/config.yaml` 并保存即可，无需重启容器。任务和推送设置在下一轮生效，定时运行的开关和间隔约 5 秒内生效。配置、日志和推送去重记录都保存在 `mimikko-autosign/` 中。

## 签到和任务失败推送（Server酱 Max）

在 `config.yaml` 的 serverchan_sendkey 项填写你的 Server酱 Max KEY(以scx-开头的key），就可以开启消息推送。

```yaml
Task:
  Sign:
    enable: True
    serverchan_sendkey: "填入你的 Server酱 Max SendKey"
```

保持脚本运行并启用 `Basic.scheduler_mode`，或用已有的定时任务每天运行 `python main.py`。脚本确认今日已签到后会发送日期和连续签到天数，包括当天已经手动签到的情况。按北京时间每个脚本目录每天推送一次，去重记录保存在 `log/serverchan.sqlite3`。推送失败时，后续运行会重试。留空 `serverchan_sendkey` 即可关闭推送。

如果每日签到、登录或其他启用的功能运行失败（不包括能源值不足、工作角色上限等正常游戏限制），脚本会在本轮结束时汇总失败项目并附带错误摘要发送一条通知，详情保存在 `log/main.log`。即使关闭每日签到，只要配置了 `serverchan_sendkey`，其他功能的失败通知仍会发送。相同失败项目按北京时间每个自然日去重推送一次（当天出现新的失败项目会立即补推，跨天未恢复会在次日再次提醒），去重记录同样保存在 `log/serverchan.sqlite3`。

## 说明
这只是一个脚本，不要期望有太多功能。  
## 更新
20261105:
- fix bug：`api4_mimikko_cn.cer` 过期导致所有任务报错 `CERTIFICATE_VERIFY_FAILED`
    - 原因：旧文件是 `*.mimikko.cn` 的网站证书本身（2026-09-23 到期），服务器换新证书后校验失败
    - 现改为签发机构的 CA 证书（DigiCert Global Root G2 + RapidSSL TLS RSA CA G1），以后服务器续签证书无需再更新此文件
    - 已部署的用户只需替换这个文件

20250321:(`config.yaml`有变动注意修改。)
- 9周年活动相关内容添加
- 升级app版本4.2.8.2(config.yaml中mimikko_version: "40215")
- Travel(助手出游): add 大洋洲相关内容
- CoinMall(硬币商店): add 额外换取9周年活动添加物品
- 助手列表更新

20240419:
- fix bug: 等待300s,连接超时
- CoinMall(硬币商店):add 高级物资调换券兑换复刻服装，贵重物品开启需谨慎
- CoinMall(硬币商店):del 过期物品兑换项
- `config.yaml`有变动注意修改，为避免错误操作 按需启用各功能

20240407: 
- update: config_example.yaml中错误的默认操作(then_do_task)
    [line:65]OrdinaryWork错误的指向了task_travel
- update: readme.md 新增"可支持操作(then_do_task)"解释字段

20240406：
- fix bug：log文件夹创建错误[#8](https://github.com/zfjdhj/mimikkoAutoSignV4/issues/8)
- OrdinaryWork(公会悬赏),Task(助手任务),Travel(助手出游)：add 等待300秒即将完成的任务
(防止由于网络延时，致使任务完成延后至下一脚本循环，浪费时间收益)
- OrdinaryWork(公会悬赏),Task(助手任务),Travel(助手出游)：add 等待时间完成后执行操作
(用于完成一些自定义操作)

    例如：一个助手同时处于“公会悬赏”，“助手任务”，“助手出游”名单中
    ，即config文件，work_characters，task_characters，travel_characters中  
    默认情况下：等待300s完成任务“助手出游”，仍会安排“助手出游”  
    自定义：`then_do_task: task_ordinary_work`后，待300s后会安排“公会悬赏”。  
    即目前助手优先级：大时间循环下参考config中task先后顺序，等待300s时参考`then_do_task`

- `config.yaml`有变动注意修改，为避免错误操作 按需启用各功能

20240331：
- fix bug：Travel:'ExchangePostcard'
- fix bug：Travel:移动下一区域

20240322：
- CoinMall(硬币商店): add 额外换取活动添加物品
- fix bug

20240320：
- EnergyCenter(能源中心)：add 自动使用电力充能券
- OrdinaryWork(公会悬赏)：add 自动使用工作刷新券
- OrdinaryWork(公会悬赏)：add 优先完成低等级耗时少的任务
- Travel(助手出游): add 旅行区域满人跳转下一区域
- Travel(助手出游): add 明信片兑换

- Travel(助手出游): add 自行添加助手指定区域出游  


