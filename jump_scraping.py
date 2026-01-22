import requests
from bs4 import BeautifulSoup
import time
import pandas as pd
import sys
import os

# --- 設定 ---
# ※文字化け対策（Windows用）
sys.stdout.reconfigure(encoding='utf-8')

START_YEAR = 2015  # 必要に応じて変更してください
END_YEAR = 2025    # 必要に応じて変更してください
BASE_URL = "https://jajanken.net"
SLEEP_TIME = 2.0

def get_soup(url):
    try:
        res = requests.get(url)
        res.raise_for_status()
        return BeautifulSoup(res.content, 'html.parser')
    except Exception as e:
        print(f"Error: {e}")
        return None

def main():
    all_data = []
    seen_urls = set()

    print(f"データ収集を開始します... ({START_YEAR}年 - {END_YEAR}年)")

    # 1. 年ごとのループ
    for year in range(START_YEAR, END_YEAR + 1):
        year_url = f"{BASE_URL}/years/{year}/"
        print(f"Checking Year: {year}...")
        
        soup_year = get_soup(year_url)
        if not soup_year:
            continue

        # 漫画ページへのリンクを取得
        manga_links = soup_year.select('a[href^="/sakuhins/"]')
        
        target_urls = []
        for link in manga_links:
            href = link.get('href')
            full_url = BASE_URL + href
            if full_url not in seen_urls:
                target_urls.append(full_url)
                seen_urls.add(full_url)
        
        print(f"  -> {len(target_urls)} works found (new).")

        # 2. 漫画ごとのループ
        for url in target_urls:
            time.sleep(SLEEP_TIME)
            
            soup_work = get_soup(url)
            if not soup_work:
                continue

            # タイトル取得
            h1_tag = soup_work.find('h1')
            title = h1_tag.text.strip() if h1_tag else "不明"

            # 【追加】開始号の取得 (serialization-duration クラス内の最初のリンク)
            start_issue = "不明"
            duration_div = soup_work.find('div', class_='serialization-duration')
            if duration_div:
                first_link = duration_div.find('a')
                if first_link:
                    start_issue = first_link.text.strip()

            # 連載中かどうかの判定
            body_text = soup_work.get_text()
            is_ongoing = "連載中" in body_text

            # 掲載順位の取得
            rank_cells = soup_work.select('td.order')
            
            ranks = []
            for cell in rank_cells:
                text = cell.text.strip()
                if text.isdigit():
                    ranks.append(int(text))
            
            total_chapters = len(ranks)

            # データ除外判定
            if total_chapters < 10:
                continue
            
            if is_ongoing and total_chapters < 50:
                print(f"    Skip: {title} (連載中で{total_chapters}話のため判定不能)")
                continue

            # 特徴量作成
            first_10_ranks = ranks[:10]
            avg_rank_10 = sum(first_10_ranks) / 10

            # 正解ラベル作成 (50話以内打ち切り判定)
            if total_chapters <= 50:
                target = 1 # 打ち切り
            else:
                target = 0 # 生存

            # 保存するデータ
            row = {
                'title': title,
                'start_issue': start_issue, # ★ここに追加されました
                'target': target,
                'total_chapters': total_chapters,
                'avg_rank': avg_rank_10,
                'is_ongoing': is_ongoing
            }
            # 1話〜10話の順位を追加
            for i, r in enumerate(first_10_ranks):
                row[f'rank_{i+1}'] = r
            
            all_data.append(row)
            print(f"    Fetched: {title} (Start: {start_issue}, Total: {total_chapters})")

    # 3. CSV保存
    if all_data:
        df = pd.DataFrame(all_data)
        
        # カラムの並び順を整える
        cols = ['title', 'start_issue', 'target', 'total_chapters', 'avg_rank'] + \
               [f'rank_{i+1}' for i in range(10)] + ['is_ongoing']
        
        existing_cols = [c for c in cols if c in df.columns]
        df = df[existing_cols]
        
        # スクリプトと同じ場所に保存
        current_dir = os.path.dirname(os.path.abspath(__file__))
        save_path = os.path.join(current_dir, 'jump_cutoff_dataset.csv')
        
        df.to_csv(save_path, index=False, encoding='utf-8-sig')
        print(f"\n完了！ '{save_path}' に作成しました。")
    else:
        print("\nデータが見つかりませんでした。")

if __name__ == "__main__":
    main()