Hand Range ｜ 食指瞄準，拇指射擊
================================

在 Windows 的「白客松」資料夾雙擊 run.cmd，輸入數字後按 Enter。
程式會自動使用指定的 Python，無需先啟動虛擬環境。
想知道程式怎麼運作，請閱讀同目錄的「程式導覽.md」。

第 1 階段　選 1，預覽手勢
-------------------------
• 請讓鏡頭看見手腕、掌心和指尖。一次只用一隻手，手指不要正對鏡頭。
• 一旦追蹤到食指尖，準星就會跟著移動，完全攤開手掌也能練習瞄準。
• 準備射擊時伸出食指，可以微彎。中指、無名指或小指中至少彎曲一根。
• 相機視窗的白線代表拇指張開幅度。先抬起拇指讓白線進入
  右側綠區，看到 READY 後，把拇指壓向食指根部，讓白線進入左側橘區。
• 看到 FIRE 且射擊次數增加 1 就成功了。持續壓著不會連發，重抬才會再上膛。
• 點一下相機預覽視窗，按 Q 或 Esc 關閉相機，回到選單。

若一直沒有 READY 或壓下卻沒反應，請點一下相機視窗再校正，遊戲中也可以操作。
1. 保持食指伸直、拇指抬起約半秒，按 U。
2. 拇指壓到食指根部附近，維持約半秒，按 D。
3. 看到「校正已儲存」即完成。只儲存兩個數值到 calibration.json，下一次自動套用。
   從 U 到 D 之間會暫停射擊。若兩個姿勢太接近，請重按 U、D，或按 R 還原自動判定。
若連骨架都沒出現，請先讓整隻手入鏡，增加正面光線並避免背景太雜。

第 2 階段　選 2，驗證 Unity 連線
--------------------------------
程式會啟動 Windows 版遊戲，不開相機，自動輪流向三隻小怪開 9 槍。
在全新的場次，預期右上角會顯示 SHOTS 09、HITS 09、K.O. 03。
每隻小怪有 2 點生命，擊倒後 1.8 秒重生。試射後可保留遊戲視窗進入下一階段。
沒有 Python 訊號時，也能以滑鼠點擊怪物。遊戲視窗按 Esc 可以退出。

第 3 階段　選 3，用自己的手打怪
-------------------------------
把相機預覽移到旁邊，瞄準小怪身體。準星變綠後壓下拇指。
遊戲不需要一直取得鍵盤焦點。若遊戲已開，會沿用原視窗，分數也會延續。
結束時，在相機視窗按 Q 關閉相機，再到遊戲視窗按 Esc，選單輸入 0 離開。
關閉遊戲視窗不會自動關相機。若 WSL 無法啟動，可選 5 預覽、選 4 打怪。

專案與環境
----------
• Windows 相機與啟動器使用 ..\virtual_environment\.venvs\whitathon\Scripts\python.exe。
• 選項 1、3 使用 Ubuntu WSL 的 ~/.venvs/whitathon/bin/python 做辨識。
  Windows 的 OpenCV 在本機讀圖及鏡射，透過子程序管線把每幀交給 WSL。
  WSL 回傳點位、手勢與拇指距離。程式不錄影，也不將攝影機畫面傳到網際網路。
• 選項 4、5 在 Windows 本機辨識，無須 WSL。這兩種環境共用校正值。
• 模型放在 models\hand_landmarker.task。缺少模型時會從 Google 下載並驗證 SHA-256。
  https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker/python
• 本機已有 Windows 版 HandRange\Build\HandRange.exe，請保留旁邊的資源和 DLL。
  Git 忽略 Build、模型、個人校正值與 Unity 快取。換電腦時請按下方說明重建。

在 Unity 編輯器執行或重建
-------------------------
1. 在 Unity Hub 加入 HandRange 資料夾，使用 Unity 2022.3.9f1。
2. 打開 Assets/HandRange/HandRange.unity，按 Play。小怪與場景會在 Play 時生成。
3. 回到 run.cmd 選 2 或 3。不要同時執行編輯器的 Play 和獨立遊戲。
4. 改完腳本後，停止 Play 並關閉獨立遊戲，從 Hand Range > Build Windows 重建。

要接到其他 3D 場景時，複製 Assets/HandRange/Scripts 中的 HandGunReceiver.cs、
HandGunShooter.cs、RangeMonster.cs。攝影機掛前兩個元件，怪物掛 RangeMonster
及非 Trigger 的 3D Collider，確認攝影機上的 hitLayers 包含怪物所在圖層。
若已有自己的戰鬥系統，只需掛 HandGunReceiver，訂閱 Fired 事件即可。
事件參數為左下角原點的 Unity viewport 座標，可直接交給 Camera.ViewportPointToRay。

訊號流程
--------
tracker.py 讀取 MediaPipe 的 21 個關節點。gesture.py 用指節彎曲程度辨識手勢，
以拇指尖距離食指近端的距離除以掌寬得到 gap。自動模式初始抬起門檻 0.36、壓下門檻 0.21。
沒有校正檔也沒有指定 --up 或 --down 時，會依張開幅度自動調整開火及再次待發的門檻。
準星用最近三幀的中位數濾掉跳點，略過小幅晃動。壓下拇指時會沿用按壓前的瞄準位置。
手指短暫彎曲時最多保留待發 0.12 秒，這段期間不會射擊。整隻手消失會立即解除待發。
handTracking.py 每幀傳一個 JSON 到本機 UDP 127.0.0.1 的 5052 埠。
v 為協定版本，session 和 seq 用於去除重複封包。x、y 是左上角為原點的 0 到 1
座標。aiming 表示有效手勢，armed 表示已待發，fire 只在扣動的那一幀為 true。
Unity 會反轉 y 軸，超過 0.4 秒沒收到資料就清除準星。UDP 不保證補送遺失的事件。

PowerShell 個別測試（先切換到白客松）
--------------------------------------
$py = '..\virtual_environment\.venvs\whitathon\Scripts\python.exe'
& $py -m unittest -v
& $py .\handTracking.py --check --wsl
& $py .\handTracking.py --preview --wsl
& $py .\handTracking.py --demo --shots 9
& $py .\handTracking.py --wsl
.\run.cmd --test

--check 用空白圖驗證模型。移除 --wsl 可改在 Windows 辨識。
--demo 和一般辨識指令只送訊號，請先啟動遊戲。run.cmd --test 會另啟背景遊戲、
自動驗證命中與重生，結果記錄在 HandRange\Build\verify.log，請先關閉其他遊戲實例。
預設攝影機為 0。若選到其他裝置，可試 & $py .\handTracking.py --preview --camera 1。
若提示 PORT BUSY，請確認 5052 埠只有一個接收端，另開相機前先結束前一次預覽。

換電腦時的 Windows 安裝（Python 3.11）
--------------------------------------
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
使用上述 Unity 選單建立 Windows 版遊戲，再雙擊 run.cmd 選 5、2、4。
requirements.txt 只用於 Windows。不要用它覆蓋現成的 WSL 環境。
