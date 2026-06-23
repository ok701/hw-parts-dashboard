"""ST JSON 병합 스크립트.

여러 유형(st_discrete/..., st_module.json)을 읽어 하나의 후보 목록 파일로 병합하고
간단한 통계(component_group 카운트)를 출력합니다.
"""

import json
import os

def merge_st_json():
    # 경로 설정
    base_path = os.path.join("data", "processed", "switching_devices")
    input_files = [
        "st_discrete.json",
        "st_gate.json",
        "st_ipm.json",
        "st_module.json"
    ]
    output_file = "st_all_candidates.json"
    output_path = os.path.join(base_path, output_file)
    
    merged_data = []
    group_counts = {}
    
    # 1. 파일 읽기 및 병합
    for filename in input_files:
        file_path = os.path.join(base_path, filename)
        if not os.path.exists(file_path):
            print(f"[경고] 파일을 찾을 수 없어 건너뜁니다: {filename}")
            continue
            
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # 배열 합치기
            merged_data.extend(data)
            
            # 통계 계산
            for item in data:
                group = item.get("component_group", "unknown")
                group_counts[group] = group_counts.get(group, 0) + 1
                
        except Exception as e:
            print(f"[오류] {filename} 읽기 실패: {e}")

    # 2. 결과 저장
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(merged_data, f, indent=4, ensure_ascii=False)
        
        # 3. 결과 출력
        print(f"Merged ST JSON saved:\n{output_path}")
        print(f"\ntotal items: {len(merged_data)}")
        
        print("\ncomponent_group count:")
        for group in sorted(group_counts.keys()):
            print(f"{group}: {group_counts[group]}")
            
    except Exception as e:
        print(f"[오류] 병합 파일 저장 실패: {e}")

if __name__ == "__main__":
    merge_st_json()
