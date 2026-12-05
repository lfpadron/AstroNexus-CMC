from apps.real_estate.cli import CatalogCommand


class Command(CatalogCommand):
    operation = "bootstrap_cmc_catalog"
