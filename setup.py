import os

from setuptools import Extension, setup

ext_modules = []
if os.getenv("HELX_BUILD_C_EXT") == "1":
    ext_modules.append(
        Extension(
            name="app.perf._accelerator_c",
            sources=["app/perf/_accelerator_c.c"],
        )
    )

setup(ext_modules=ext_modules)
