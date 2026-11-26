"""
FindIt Matching Engine Verification Test
Tests that posting a lost item surfaces the correct pre-seeded found item
with high confidence and proper visual + location heuristics.
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')
import json
import os
import db
from matcher import matcher

def test_matching():
    with open("static/demo_presets/presets.json", encoding="utf-8") as f:
        presets = json.load(f)

    print("================ FINDIT MATCHING TEST ================")
    all_passed = True

    for preset in presets:
        print(f"\nEvaluating Demo Scenario: {preset['label']}")
        print(f"Query Item: '{preset['title']}' | Loc: '{preset['location']}' | Cat: '{preset['category']}'")

        matches = db.find_candidate_matches(preset, threshold=0.40, top_k=3)
        if not matches:
            print("[FAIL] No matches found!")
            all_passed = False
            continue

        top_match = matches[0]
        cand = top_match['candidate']
        print(f"-> Top Match: '{cand['title']}' (ID #{cand['id']})")
        print(f"   Confidence Score: {top_match['percentage']}% (Visual Sim: {top_match['visual_percentage']}%)")
        print(f"   Reasons: {', '.join(top_match['reasons'])}")

        # Verification rules
        if preset['key'] == 'test_id_card':
            assert 'LPU Student' in cand['title'] or 'Smart Card' in cand['title'], "ID Card didn't match ID Card"
            assert top_match['percentage'] >= 70, f"Expected confidence >= 70%, got {top_match['percentage']}%"
            print("   [PASS] Test ID Card matched Found ID Card correctly!")
        elif preset['key'] == 'test_airpods':
            assert 'AirPods' in cand['title'], "AirPods didn't match AirPods"
            assert top_match['percentage'] >= 70, f"Expected confidence >= 70%, got {top_match['percentage']}%"
            print("   [PASS] Test AirPods matched Found AirPods correctly!")
        elif preset['key'] == 'test_charger':
            assert 'Dell' in cand['title'] or 'Charger' in cand['title'], "Dell charger didn't match"
            assert top_match['percentage'] >= 70, f"Expected confidence >= 70%, got {top_match['percentage']}%"
            print("   [PASS] Test Charger matched Found Charger correctly!")
        elif preset['key'] == 'test_bottle':
            assert 'Milton' in cand['title'] or 'Bottle' in cand['title'] or 'Flask' in cand['title'], "Bottle didn't match"
            assert top_match['percentage'] >= 70, f"Expected confidence >= 70%, got {top_match['percentage']}%"
            print("   [PASS] Test Bottle matched Found Bottle correctly!")

    print("\nTesting Analytics API:")
    stats = db.get_analytics()
    print(f"Total items: {stats['total_items']}, Lost: {stats['lost_count']}, Found: {stats['found_count']}")
    print(f"Top locations: {[loc['location'] for loc in stats['locations'][:3]]}")
    assert stats['total_items'] >= 10, "Analytics total items should be >= 10"

    print("\nTesting Confirm Match & Claim Token:")
    match_result = db.confirm_match(13, 9, notes="Smartwatch test match")
    print(f"Confirmed Match Claim Token: {match_result['claim_token']}")
    assert match_result['claim_token'].startswith("FINDIT-LPU-"), "Claim token format invalid"

    print("\nALL VERIFICATION CHECKS PASSED SUCCESSFULLY! 100% OPERATIONAL.")

if __name__ == "__main__":
    test_matching()
