from setuptools import Extension, setup

setup(
    name="helx-hybrid-accelerators",
    version="0.1.0",
    ext_modules=[
        Extension(
            name="app.perf._accelerator_c",
            sources=["app/perf/_accelerator_c.c"],
        )
    ],
)
