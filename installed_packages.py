
""





































from __future__ import annotations

import roof_systems as _roof_systems
import shared_category_registry as _categories



INSTALLED_PACKAGES = ("wood_shake", "modbit")


def _require_installed(registered, what):
    missing = [p for p in INSTALLED_PACKAGES if p not in registered]
    if missing:
        raise _categories.RegistryWiringError(
            f"FRAME installed_packages: {what} did not register installed package(s) {missing} (registered: "
            f"{sorted(registered)}). The manifest and its import lines disagree. (ARC-05a)")


def install_vocabulary():
    ""
    import wood_shake_categories   
    import modbit_categories       
    _require_installed(_categories.registered_packages(), "install_vocabulary()")
    return tuple(INSTALLED_PACKAGES)





ASSEMBLY_ENTRY_PACKAGES = INSTALLED_PACKAGES


def install_roof_systems(packages=None):
    ""

    wanted = tuple(INSTALLED_PACKAGES) if packages is None else tuple(packages)
    unknown = [p for p in wanted if p not in INSTALLED_PACKAGES]
    if unknown:
        raise _categories.RegistryWiringError(
            f"FRAME installed_packages: {unknown} are not installed packages (installed: {list(INSTALLED_PACKAGES)}). "
            f"(ARC-05a)")
    install_vocabulary()
    if "wood_shake" in wanted:
        import wood_shake_geometry     
    if "modbit" in wanted:
        import modbit_geometry         
    missing = [p for p in wanted if p not in _roof_systems.registered()]
    if missing:
        raise _categories.RegistryWiringError(
            f"FRAME installed_packages: install_roof_systems() did not register installed package(s) {missing} "
            f"(registered: {sorted(_roof_systems.registered())}). The manifest and its import lines disagree. (ARC-05a)")
    return wanted


def install_assembly_roof_systems():
    ""
    return install_roof_systems(ASSEMBLY_ENTRY_PACKAGES)
