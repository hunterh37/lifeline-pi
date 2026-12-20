# Pose model

`pose_landmarker_full.task` is Google's MediaPipe Pose Landmarker model ("full" variant, float16),
used unchanged by the Studio's camera panel for pose tracking in the browser.

- Downloaded from: https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task
- Size: 9,398,198 bytes
- SHA-256: `5134a3aad27a58b93da0088d431f366da362b44e3ccfbe3462b3827a839011b1`
- License: Apache-2.0, as stated on the model card:
  https://huggingface.co/litert-community/MediaPipe-PoseLandmarker-Full
- Guide: https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker

Limits named on that model card that matter here: more than one person in the frame, people more than
4 m from the camera, and frames where the head is not visible. It lists life-critical decisions as out of
scope. The Studio uses the model only to help label recordings, never to decide whether someone fell.
The card says nothing about people lying on the floor; accuracy for that has not been measured here.

It is committed so the Studio needs no network access for pose tracking. To try the "lite" or "heavy"
variant, download it next to this file and change `POSE_MODEL` in `src/camera/pose.ts`.
