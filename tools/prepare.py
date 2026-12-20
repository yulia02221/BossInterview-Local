from pathlib import Path
import shutil
base=Path(__file__).resolve().parents[1]
d=base/'recovered/modules'
for src in (base/'client/_internal').iterdir():
    if src.is_dir():
        shutil.copytree(src,d/src.name,dirs_exist_ok=True)
    elif src.suffix.lower() not in {'.dll','.zip','.pyd'}:
        shutil.copy2(src,d/src.name)
shutil.copy2(d/'config.example.yaml',base/'recovered/config.example.yaml')
shutil.copytree(d/'resources',base/'recovered/packaging/desktop/resources',dirs_exist_ok=True)
print('Resources copied')
