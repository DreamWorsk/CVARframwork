from framework.loader import load_config, load_component
from framework.pipeline import ARPipeline

def main():
    config = load_config("config.yaml")
    
    source = load_component("source", config["source"]["type"], config["source"].get("params", {}))
    detector = load_component("detector", config["detector"]["type"], config["detector"].get("params", {}))
    renderer = load_component("renderer", config["renderer"]["type"], config["renderer"].get("params", {}))
    
    pipeline = ARPipeline(source, detector, renderer)
    pipeline.run()

if __name__ == "__main__":
    main()