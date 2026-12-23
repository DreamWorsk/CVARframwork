from framework.markers import save_marker, save_print_sheet
from framework.route import load_route


def main():
    route = load_route("routes/demo_museum.yaml")
    for path in (save_marker(point["marker_id"]) for point in route["points"]):
        print(path)
    print(save_print_sheet(route["points"]))


if __name__ == "__main__":
    main()
