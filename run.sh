set -euo pipefail
W=/kaggle/working; T=/tmp/tf; mkdir -p $W/frames $W/preview $T/a; cd $T
nvidia-smi -L || { echo 'NO GPU: Session options > Accelerator > GPU T4 x2'; exit 1; }
apt-get update -qq && apt-get install -y -qq libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libxkbcommon0 libsm6 ffmpeg >/dev/null
curl -sSfL -o b.tar.xz https://download.blender.org/release/Blender4.2/blender-4.2.3-linux-x64.tar.xz
tar xf b.tar.xz
B=$T/blender-4.2.3-linux-x64/blender
curl -sSfL -o a/env.hdr https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/autoshop_01_2k.hdr
curl -sSfL -o scene.py https://raw.githubusercontent.com/hmsojibol999-commits/control-center/f40f485/scripts/alt_turbofan.py
R=https://raw.githubusercontent.com/hmsojibol999-commits/engine-gpu-lab/kaggle
curl -sSfL -o anim.py $R/anim.py
curl -sSfL -o voice.py $R/voice.py
pip install -q 'kokoro>=0.9.4' soundfile
python voice.py $T

echo '== preview + speed test =='
N=$(nvidia-smi -L | wc -l)
CUDA_VISIBLE_DEVICES=0 $B -b --factory-startup --python-exit-code 1 -P anim.py -- $W/preview $T/a preview 0 $N | grep -E 'PREVIEW|SETTINGS|Error|Traceback|line [0-9]+'

echo '== full render =='
pids=()
for ((i=0;i<N;i++)); do
  CUDA_VISIBLE_DEVICES=$i $B -b --factory-startup --python-exit-code 1 -P anim.py -- $W/frames $T/a full $i $N | grep --line-buffered -E 'FRAME|Error|Traceback|line [0-9]+' &
  pids+=($!)
done
for p in "${pids[@]}"; do wait $p; done

ffmpeg -y -loglevel error -framerate 24 -start_number 0 -i $W/frames/f%05d.jpg -i voice.wav -vf "subtitles=subs.srt:force_style='FontName=DejaVu Sans,Bold=1,FontSize=13,Outline=2,MarginV=55'" -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k -af loudnorm=I=-14:TP=-1.5 -shortest $W/turbofan.mp4
echo "DONE: $W/turbofan.mp4"
