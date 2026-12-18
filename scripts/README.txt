STAGE 4 - continue your pipeline (put these files in the SAME folder as your detect.py v8)

Run order (Anaconda Prompt / terminal, inside that folder):

1) python extract_temps_v2.py --data "<your dataset folder>" --cache "<new cache_v2 folder>"
   (like your extract_temps.py, but fixes image rotation using EXIF; resumable)
2) python detect.py            (your own Stage 2, optional - make sure its CACHE path points to cache_v2)
3) python features.py --cache "<cache_v2>" --out "<results>"
   -> hotspot_features.csv (one row per hotspot) + image_summary.csv
4) python label_sheet.py --cache "<cache_v2>" --features "<results>\hotspot_features.csv" --out "<results>\label_sheets" --n 300
   -> sheet_001.png ... and labels.csv. YOU look at the sheets and fill the 'label' column (1 fault-like, 0 harmless, blank = unsure).
5) python train_model.py --features "<results>\hotspot_features.csv" --labels "<results>\label_sheets\labels.csv" --out "<results>\model"
   -> model_comparison.csv, confusion_matrices.png, feature_importance.png, rf_model.joblib
6) python predict.py --npy "<cache_v2>\Circuit Breakers\FLIR2296.npy" --model "<results>\model\rf_model.joblib"

Honest note for the report: labels are your own visual judgement (the dataset has no fault labels), so the model
measures agreement with your judgement, not with real maintenance records. Compare it against the rule baseline.
