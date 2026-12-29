import { CustomerAddress } from '@portal/interactions/address';
import { patch } from '@web/core/utils/patch';
import { rpc } from '@web/core/network/rpc';

function isVietnamCode(code) {
    return (code || '').toUpperCase() === 'VN';
}

patch(CustomerAddress.prototype, {
    setup() {
        super.setup();
        this.addListener(this.addressForm, 'change', (ev) => {
            if (ev.target && ev.target.name === 'city') {
                this.onChangeVnWard();
            }
        });
    },

    async _onChangeCountry(init = false) {
        const prevCity = this.addressForm.city ? this.addressForm.city.value : '';
        const prevWardId = this.addressForm.vn_ward_id ? this.addressForm.vn_ward_id.value : '';

        await super._onChangeCountry(init);

        const isVn = isVietnamCode(this._getSelectedCountryCode());
        this._syncCityWidget(isVn, init ? prevCity : '');
        this._applyVnLabelsAndOrder(isVn);

        if (isVn) {
            const stateId = parseInt(this.addressForm.state_id?.value);
            const wardSelect = this.addressForm.city;
            const hasPreloaded = wardSelect && wardSelect.tagName === 'SELECT' && wardSelect.options.length > 1;
            if (stateId && (!init || !hasPreloaded)) {
                await this._loadVnWards(stateId, init ? prevCity : '', init ? prevWardId : '');
            } else if (!stateId && wardSelect && wardSelect.tagName === 'SELECT') {
                this._resetWardOptions(wardSelect, 'Chọn tỉnh / thành phố trước...');
            }
            this._syncHiddenWardId();
        } else if (this.addressForm.vn_ward_id) {
            this.addressForm.vn_ward_id.value = '';
        }
    },

    async onChangeState() {
        if (!isVietnamCode(this._getSelectedCountryCode())) {
            return;
        }
        const stateId = parseInt(this.addressForm.state_id?.value);
        if (this.addressForm.vn_ward_id) {
            this.addressForm.vn_ward_id.value = '';
        }
        if (!stateId) {
            if (this.addressForm.city && this.addressForm.city.tagName === 'SELECT') {
                this._resetWardOptions(this.addressForm.city, 'Chọn tỉnh / thành phố trước...');
            }
            return;
        }
        await this._loadVnWards(stateId, '', '');
    },

    onChangeVnWard() {
        this._syncHiddenWardId();
    },

    _syncHiddenWardId() {
        const hidden = this.addressForm.vn_ward_id;
        const cityEl = this.addressForm.city;
        if (!hidden || !cityEl || cityEl.tagName !== 'SELECT') {
            return;
        }
        const selected = cityEl.selectedOptions[0];
        hidden.value = selected?.dataset?.wardId || '';
    },

    _syncCityWidget(isVn, currentCity) {
        const divCity = this.addressForm.querySelector('#div_city');
        if (!divCity) {
            return;
        }
        const currentEl = divCity.querySelector('[name="city"]');
        if (isVn && currentEl?.tagName !== 'SELECT') {
            const select = document.createElement('select');
            select.id = 'o_city';
            select.name = 'city';
            select.className = 'form-select';
            select.required = true;
            this._resetWardOptions(select, 'Chọn phường / xã / đặc khu...');
            currentEl.replaceWith(select);
        } else if (!isVn && currentEl?.tagName !== 'INPUT') {
            const input = document.createElement('input');
            input.id = 'o_city';
            input.type = 'text';
            input.name = 'city';
            input.className = 'form-control';
            input.value = currentCity || '';
            currentEl.replaceWith(input);
        }
    },

    _resetWardOptions(select, placeholder) {
        select.replaceChildren();
        const opt = new Option(placeholder, '');
        select.appendChild(opt);
    },

    async _loadVnWards(stateId, selectedCity, selectedWardId) {
        const select = this.addressForm.city;
        if (!select || select.tagName !== 'SELECT') {
            return;
        }
        this._resetWardOptions(select, 'Đang tải phường / xã...');
        const data = await this.waitFor(rpc(`/gocsetup/vn_wards/${stateId}`, {}));
        const wards = data?.wards || [];
        this._resetWardOptions(select, 'Chọn phường / xã / đặc khu...');

        let matched = false;
        wards.forEach((ward) => {
            const option = new Option(ward.name, ward.name);
            option.dataset.wardId = String(ward.id);
            if (
                (selectedWardId && String(ward.id) === String(selectedWardId)) ||
                (!selectedWardId && selectedCity && ward.name === selectedCity)
            ) {
                option.selected = true;
                matched = true;
            }
            select.appendChild(option);
        });

        if (selectedCity && !matched) {
            const legacyOpt = new Option(`${selectedCity} (cũ - chọn lại phường/xã)`, selectedCity);
            legacyOpt.dataset.legacy = '1';
            legacyOpt.selected = true;
            select.insertBefore(legacyOpt, select.options[1] || null);
        }
        this._syncHiddenWardId();
    },

    _applyVnLabelsAndOrder(isVn) {
        const divCountry = this.addressForm.querySelector('#div_country');
        const divState = this.addressForm.querySelector('#div_state');
        const divCity = this.addressForm.querySelector('#div_city');
        const divStreet = this.addressForm.querySelector('#div_street');
        const divStreet2 = this.addressForm.querySelector('#div_street2');
        const divZip = this.addressForm.querySelector('#div_zip');

        const setLabel = (div, text, optional = false) => {
            const label = div?.querySelector('label');
            if (label) {
                label.textContent = text;
                label.classList.toggle('label-optional', optional);
            }
        };

        if (isVn) {
            setLabel(divCountry, 'Quốc gia', false);
            setLabel(divState, 'Tỉnh / Thành phố', false);
            setLabel(divCity, 'Phường / Xã / Đặc khu', false);
            setLabel(divStreet, 'Địa chỉ chi tiết (số nhà, tên đường, tòa nhà...)', false);
            setLabel(divStreet2, 'Ghi chú thêm', true);

            if (this.addressForm.state_id) {
                this.addressForm.state_id.required = true;
                const firstOpt = this.addressForm.state_id.options[0];
                if (firstOpt && !firstOpt.value) {
                    firstOpt.textContent = 'Chọn tỉnh / thành phố...';
                }
            }
            if (this.addressForm.city) {
                this.addressForm.city.required = true;
            }
            if (this.addressForm.street) {
                this.addressForm.street.placeholder = 'Số nhà, tên đường, tòa nhà...';
            }
            if (this.addressForm.street2) {
                this.addressForm.street2.placeholder = 'Ví dụ: Gọi trước khi giao, gửi bảo vệ tầng 1...';
            }
            if (divState) {
                divState.style.display = '';
            }
            if (divZip) {
                divZip.style.display = 'none';
            }

            // Đảm bảo thứ tự DOM khớp luồng Việt Nam: Quốc gia -> Tỉnh/TP -> Phường/Xã -> Địa chỉ chi tiết -> Ghi chú thêm
            const ordered = [divCountry, divState, divCity, divStreet, divStreet2].filter(Boolean);
            for (let i = 0; i < ordered.length - 1; i++) {
                ordered[i].after(ordered[i + 1]);
            }
        } else {
            setLabel(divCountry, 'Country', false);
            setLabel(divState, 'State / Province', !this.addressForm.state_id?.required);
            setLabel(divCity, 'City', false);
            setLabel(divStreet, 'Street and Number', false);
            setLabel(divStreet2, 'Ghi chú thêm', true);
            if (this.addressForm.state_id) {
                const firstOpt = this.addressForm.state_id.options[0];
                if (firstOpt && !firstOpt.value) {
                    firstOpt.textContent = 'State / Province...';
                }
            }
        }
    },
});
