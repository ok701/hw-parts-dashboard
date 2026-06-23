"""ST JSON 검사 스크립트.
체크할 폴더: data/processed/switching_devices

- 파일별 항목 개수 출력
- component_group별 통계 집계
- required_fields에 정의된 필드 누락 레코드 목록 출력
"""

import json
import os

def check_st_json():
    # 데이터 경로 설정
    base_path = os.path.join("data", "processed", "switching_devices")
    files = [
        "st_discrete.json",
        "st_gate.json",
        "st_ipm.json",
        "st_module.json"
    ]
    
    # 필수 필드 정의
    required_fields = [
        "company",
        "component_group",
        "source_document",
        "source_page",
        "device_category",
        "product_family",
        "part_number",
        "is_exact_part_number",
        "datasheet_status",
        "review_status"
    ]
    
    print("ST JSON 데이터 확인 결과\n")
    
    file_stats = {}
    group_counts = {}
    all_missing_fields = []
    
    for filename in files:
        file_path = os.path.join(base_path, filename)
        
        # 파일 존재 여부 확인
        if not os.path.exists(file_path):
            print(f"[오류] 파일을 찾을 수 없습니다: {file_path}")
            continue
            
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 1. 파일별 항목 개수 저장
            item_count = len(data)
            file_stats[filename] = item_count
            
            # 2. 개별 항목 검사
            for item in data:
                # component_group 통계
                group = item.get("component_group", "unknown")
                group_counts[group] = group_counts.get(group, 0) + 1
                
                # 필수 필드 누락 검사
                missing = [field for field in required_fields if field not in item]
                if missing:
                    part = item.get("part_number", "Unknown Part")
                    all_missing_fields.append(f"{filename} (PN: {part}): {', '.join(missing)}")
                    
        except json.JSONDecodeError:
            print(f"[오류] {filename} 파일이 올바른 JSON 형식이 아닙니다.")
        except Exception as e:
            print(f"[오류] {filename} 읽기 실패: {e}")

    # 결과 출력
    for filename, count in file_stats.items():
        print(f"{filename}: {count} items")
    
    print("\ncomponent_group count:")
    # 정렬된 키로 출력
    for group in sorted(group_counts.keys()):
        print(f"{group}: {group_counts[group]}")
        
    print("\nmissing fields:")
    if not all_missing_fields:
        print("없음")
    else:
        # 너무 많을 수 있으므로 처음 10개만 예시로 출력하거나 전체 출력
        for msg in all_missing_fields[:20]:
            print(msg)
        if len(all_missing_fields) > 20:
            print(f"... 외 {len(all_missing_fields) - 20}건 더 있음")

if __name__ == "__main__":
    check_st_json()
