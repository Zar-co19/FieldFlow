
from PySide6.QtCore import QObject, Signal


class VariableBindingEngine(QObject):
    """
    FieldFlow HMI Variable Binding Engine.

    Menghubungkan widget HMI dengan VariableRegistry.

    Alur:
        VariableRegistry
              |
        Binding Engine
              |
        HMI Widget

    Satu variabel dapat digunakan oleh banyak widget.
    Satu widget hanya memiliki satu binding utama pada versi awal.
    """

    # Dikirim ketika nilai sebuah variabel berubah.
    # Argument:
    #   variable_name : str
    #   variable_data : dict
    variable_changed = Signal(str, object)

    # Dikirim ketika nilai untuk widget tertentu berubah.
    # Argument:
    #   widget_id     : str
    #   variable_name : str
    #   variable_data : dict
    widget_value_changed = Signal(str, str, object)

    # Dikirim ketika binding widget dibuat atau dilepas.
    # Argument:
    #   widget_id     : str
    #   variable_name : str
    #   is_bound      : bool
    binding_changed = Signal(str, str, bool)

    def __init__(self, variable_registry, parent=None):
        super().__init__(parent)

        self.registry = variable_registry

        # Mapping widget_id -> variable_name
        self._widget_bindings = {}

        # Mapping variable_name -> set(widget_id)
        self._variable_bindings = {}

    # ==================================================
    # VARIABLE INFORMATION
    # ==================================================

    def get_available_variables(self):
        """
        Mengambil seluruh variabel yang tersedia di Registry.

        Return:
            list[dict]
        """

        if not hasattr(self.registry, "values"):
            return []

        result = []

        for name, data in self.registry.values.items():
            if not isinstance(data, dict):
                continue

            item = dict(data)
            item["name"] = name

            result.append(item)

        return sorted(
            result,
            key=lambda item: item.get("name", "").lower()
        )

    def get_variable_info(self, variable_name):
        """
        Mengambil informasi satu variabel.
        """

        data = self.registry.values.get(variable_name)

        if not isinstance(data, dict):
            return None

        return dict(data)

    def get_value(self, variable_name, default=None):
        """
        Mengambil nilai terbaru suatu variabel.
        """

        data = self.get_variable_info(variable_name)

        if data is None:
            return default

        return data.get("value", default)

    def variable_exists(self, variable_name):
        """
        Memeriksa apakah variabel tersedia di Registry.
        """

        return variable_name in self.registry.values

    # ==================================================
    # BINDING MANAGEMENT
    # ==================================================

    def bind(
        self,
        widget_id,
        variable_name,
        allow_missing=False
    ):
        """
        Menghubungkan widget dengan variabel.

        Args:
            widget_id:
                ID unik widget HMI.

            variable_name:
                Nama variabel pada VariableRegistry.

            allow_missing:
                True jika binding boleh dibuat sebelum
                variabel tersedia di Registry.

        Return:
            bool
        """

        widget_id = str(widget_id).strip()
        variable_name = str(variable_name).strip()

        if not widget_id or not variable_name:
            return False

        if not allow_missing:
            if not self.variable_exists(variable_name):
                return False

        # Lepaskan binding lama jika widget sudah terhubung.
        old_variable = self._widget_bindings.get(widget_id)

        if old_variable == variable_name:
            self._publish_widget_value(
                widget_id,
                variable_name
            )
            return True

        if old_variable:
            self._remove_variable_reference(
                widget_id,
                old_variable
            )

        # Simpan binding baru.
        self._widget_bindings[widget_id] = variable_name

        self._variable_bindings.setdefault(
            variable_name,
            set()
        ).add(widget_id)

        self.binding_changed.emit(
            widget_id,
            variable_name,
            True
        )

        # Kirim nilai awal jika sudah tersedia.
        self._publish_widget_value(
            widget_id,
            variable_name
        )

        return True

    def unbind(self, widget_id):
        """
        Melepaskan binding sebuah widget.
        """

        widget_id = str(widget_id).strip()

        variable_name = self._widget_bindings.get(widget_id)

        if not variable_name:
            return False

        self._remove_variable_reference(
            widget_id,
            variable_name
        )

        self.binding_changed.emit(
            widget_id,
            variable_name,
            False
        )

        return True

    def unbind_widget(self, widget_id):
        """
        Alias untuk unbind().
        """

        return self.unbind(widget_id)

    def _remove_variable_reference(
        self,
        widget_id,
        variable_name
    ):
        """
        Menghapus hubungan internal widget dan variabel.
        """

        self._widget_bindings.pop(widget_id, None)

        widget_ids = self._variable_bindings.get(
            variable_name
        )

        if widget_ids is not None:
            widget_ids.discard(widget_id)

            if not widget_ids:
                self._variable_bindings.pop(
                    variable_name,
                    None
                )

    # ==================================================
    # BINDING LOOKUP
    # ==================================================

    def get_widget_variable(self, widget_id):
        """
        Mendapatkan nama variabel yang terhubung
        dengan widget.
        """

        return self._widget_bindings.get(
            str(widget_id)
        )

    def get_widget_value(self, widget_id, default=None):
        """
        Mendapatkan nilai aktual berdasarkan widget ID.
        """

        variable_name = self.get_widget_variable(
            widget_id
        )

        if not variable_name:
            return default

        return self.get_value(
            variable_name,
            default
        )

    def get_widgets_for_variable(self, variable_name):
        """
        Mendapatkan seluruh widget yang menggunakan
        variabel tertentu.
        """

        widget_ids = self._variable_bindings.get(
            variable_name,
            set()
        )

        return list(widget_ids)

    def get_all_bindings(self):
        """
        Mengambil seluruh konfigurasi binding.

        Return:
            dict:
                {
                    "Tank_101": "PowerDC.voltage",
                    "Gauge_001": "PowerDC.voltage"
                }
        """

        return dict(self._widget_bindings)

    # ==================================================
    # VALUE UPDATE
    # ==================================================

    def notify_updated(self, changed_variables):
        """
        Dipanggil setelah VariableRegistry menerima ETL baru.

        Args:
            changed_variables:
                List nama variabel yang berubah.

        Contoh:
            [
                "PowerDC.voltage",
                "PowerDC.current"
            ]
        """

        if not changed_variables:
            return

        for variable_name in changed_variables:

            variable_name = str(variable_name)

            data = self.get_variable_info(
                variable_name
            )

            if data is None:
                continue

            # Beri tahu subscriber berdasarkan nama variabel.
            self.variable_changed.emit(
                variable_name,
                data
            )

            # Perbarui seluruh widget yang menggunakan
            # variabel tersebut.
            widget_ids = self.get_widgets_for_variable(
                variable_name
            )

            for widget_id in widget_ids:
                self.widget_value_changed.emit(
                    widget_id,
                    variable_name,
                    data
                )

    def refresh_all(self):
        """
        Meminta seluruh widget menerima nilai terbaru.

        Berguna ketika HMI Runtime baru dibuka.
        """

        for widget_id, variable_name in list(
            self._widget_bindings.items()
        ):
            self._publish_widget_value(
                widget_id,
                variable_name
            )

    def _publish_widget_value(
        self,
        widget_id,
        variable_name
    ):
        """
        Mengirim nilai awal atau nilai terbaru
        kepada widget yang terhubung.
        """

        data = self.get_variable_info(
            variable_name
        )

        self.widget_value_changed.emit(
            widget_id,
            variable_name,
            data
        )
