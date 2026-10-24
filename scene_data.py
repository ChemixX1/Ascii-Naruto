from base64 import b85decode
from io import BytesIO

from PIL import Image

from scene_resources.final_scene import DATA as FINAL_SCENE
from scene_resources.itachi import DATA as ITACHI
from scene_resources.madara import DATA as MADARA
from scene_resources.valley import DATA as VALLEY


_SCENES = {
    "madara": MADARA,
    "valley": VALLEY,
    "eye": ITACHI,
    "susanoo": FINAL_SCENE,
}


def load_scene(name):
    return Image.open(BytesIO(b85decode(_SCENES[name])))
