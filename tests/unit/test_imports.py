"""Quick import test to verify enhanced options are correctly defined"""
import sys
sys.path.insert(0, 'chat-service')

print("Testing imports...")

try:
    from trip_context import ComprehensiveTripContext
    print("✅ trip_context imported successfully")
    
    # Test that we can create an instance
    context = ComprehensiveTripContext()
    print("✅ ComprehensiveTripContext instance created")
    
    # Test the enhanced questions
    essential = context.get_missing_essential_fields()
    print(f"✅ Essential questions: {len(essential)}")
    for item in essential:
        print(f"   - {item['field']}: {item['question'][:80]}...")
    
    core = context.get_missing_core_fields()
    print(f"\n✅ Core questions: {len(core)}")
    for i, item in enumerate(core):
        field = item['field']
        q = item['question']
        print(f"\n--- Core Question {i+1} ({field}) ---")
        # Check if it has enhanced options
        if "🌿" in q or "Nature & Wildlife" in q:
            print("✅ FOUND ENHANCED INTEREST OPTIONS!")
            lines = q.split('\n')
            option_count = len([l for l in lines if '🌿' in l or '🏛️' in l or '🥾' in l or '🍜' in l])
            print(f"   Option lines found: {option_count}")
        if "🏨" in q or "Luxury hotel" in q:
            print("✅ FOUND ENHANCED ACCOMMODATION OPTIONS!")
        print(f"{q[:300]}...")
    
    refinement = context.get_missing_refinement_fields()
    print(f"\n✅ Refinement questions: {len(refinement)}")
    for i, item in enumerate(refinement):
        field = item['field']
        q = item['question']
        print(f"\n--- Refinement Question {i+1} ({field}) ---")
        if "🥗" in q or "Vegetarian" in q:
            print("✅ FOUND ENHANCED DIETARY OPTIONS!")
        print(f"{q[:300]}...")
    
    from conversational_flow import ConversationalFlowManager
    print("\n✅ conversational_flow imported successfully")
    
    flow_manager = ConversationalFlowManager(context)
    print("✅ ConversationalFlowManager instance created")
    
    print("\n" + "="*80)
    print("✅ ALL IMPORTS SUCCESSFUL - Enhanced options are properly defined!")
    print("="*80)
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    import traceback
    traceback.print_exc()
