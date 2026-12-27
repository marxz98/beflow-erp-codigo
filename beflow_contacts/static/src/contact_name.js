import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { useDebounced } from "@web/core/utils/timing";
import { TextField, textField } from "@web/views/fields/text/text_field";
import { useEffect, useState } from "@odoo/owl";

/** Al escribir el nombre de un contacto nuevo, muestra los que ya existen: se elige uno, o se sigue escribiendo para crear otro. */
export class ContactNameField extends TextField {
    static template = "beflow_contacts.ContactNameField";

    setup() {
        super.setup();
        this.orm = useService("orm");
        this.known = useState({ contacts: [] });
        this.search = useDebounced(() => this.lookUp(), 250);
        useEffect(
            (el) => {
                el?.addEventListener("input", this.search);
                return () => el?.removeEventListener("input", this.search);
            },
            () => [this.textareaRef.el]
        );
    }

    get isNew() {
        return !this.props.record.resId && !this.props.readonly;
    }

    async lookUp() {
        const typed = this.textareaRef.el?.value ?? "";
        const contacts = this.isNew ? await this.orm.silent.call("res.partner", "known_contacts", [typed]) : [];
        if (typed === (this.textareaRef.el?.value ?? "")) {
            this.known.contacts = contacts; // una respuesta tardía no reemplaza a la de lo último que se escribió
        }
    }

    /** Dentro de un cuadro de diálogo no hay a dónde ir: ahí solo se avisa. */
    get canOpen() {
        return !this.env.inDialog;
    }

    async use(contact) {
        const { record } = this.props;
        const mode = record.context.res_partner_search_mode;
        if (mode) {
            await this.orm.call("res.partner", "add_role", [[contact.id], mode]);
        }
        await record.discard();
        await record.model.load({ resId: contact.id }); // en la misma ficha, como al pasar de un registro a otro
    }
}

registry.category("fields").add("beflow_contact_name", { ...textField, component: ContactNameField });
