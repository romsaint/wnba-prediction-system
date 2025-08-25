from datetime import datetime, timedelta
from wnba_prediction_system_v2 import WNBAPredictionSystemV2
import json, os
from dataclasses import asdict

sys = WNBAPredictionSystemV2()
features = sys.load_and_prepare_data()
sys.train_models(features)
start = datetime.now().strftime('%Y%m%d')
end = (datetime.now()+timedelta(days=3)).strftime('%Y%m%d')
preds = sys.generate_predictions(start, end)

out = {
  'start': start,
  'end': end,
  'generated_at': datetime.now().isoformat(),
  'count': len(preds),
  'predictions': [asdict(p) for p in preds]
}

os.makedirs('data', exist_ok=True)
path = os.path.join('data','wnba_predictions_next3_raw.json')
with open(path,'w',encoding='utf-8') as f:
    json.dump(out,f,ensure_ascii=False,indent=2)
print(path)
