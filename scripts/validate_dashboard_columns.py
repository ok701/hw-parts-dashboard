"""Dashboard columns 유효성 검사 스크립트.

`data/processed/switching_devices/dashboard_columns.json`에 정의된 컬럼들이
`st_all.json` 데이터에 존재하는지(키 유무)를 검사하여 누락 리포트를 출력합니다.
"""

import json
import os

def validate_columns():
    # 경로 설정
    base_path = os.path.join("data", "processed", "switching_devices")
    columns_file = os.path.join(base_path, "dashboard_columns.json")
    data_file = os.path.join(base_path, "st_all.json")
    
    # 파일 존재 여부 확인
    if not os.path.exists(columns_file):
        print(f"[오류] 설정 파일을 찾을 수 없습니다: {columns_file}")
        return
    if not os.path.exists(data_file):
        print(f"[오류] 데이터 파일을 찾을 수 없습니다: {data_file}")
        return
        
    try:
        # 파일 로드
        with open(columns_file, 'r', encoding='utf-8') as f:
            columns = json.load(f)
        with open(data_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        # 검사할 필드 목록 추출
        required_fields = [col['field'] for col in columns]
        print(f"검사 대상 필드 ({len(required_fields)}개): {', '.join(required_fields)}")
        print(f"검사 대상 데이터 항목: {len(data)}개\n")
        
        missing_report = {} # field -> 누락된 항목 수
        
        for field in required_fields:
            missing_count = 0
            for item in data:
                if field not in item:
                    missing_count += 1
            if missing_count > 0:
                missing_report[field] = missing_count
                
        # 결과 출력
        if not missing_report:
            print("[Success] 모든 필드가 데이터에 정상적으로 존재합니다.")
        else:
            print("[Warning] 일부 필드가 데이터 항목에서 누락되었습니다:")
            for field, count in missing_report.items():
                print(f"- '{field}': {count}개의 항목에서 누락됨")
            print("\n참고: 일부 필드는 데이터 종류에 따라 비어있을 수 있지만, 키(Key) 자체가 없는지 확인한 결과입니다.")
                
    except Exception as e:
        print(f"[오류] 검증 도중 에러 발생: {e}")

if __name__ == "__main__":
    validate_columns()
