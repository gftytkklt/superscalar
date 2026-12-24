/dts-v1/;

/* Single-hart simulation platform. Compile directly with dtc. */
/ {
    model = "OOO RV64IMA";
    compatible = "ysyx,ooo";
    #address-cells = <2>;
    #size-cells = <2>;

    aliases { serial0 = &uart0; };
    chosen {
        stdout-path = "serial0:115200n8";
        bootargs = "console=ttyS0,115200 earlycon";
    };

    uart0: serial@10000000 {
        compatible = "ns16550a";
        reg = <0 0x10000000 0 8>;
        clock-frequency = <1843200>;
        current-speed = <115200>;
        reg-shift = <0>;
        reg-io-width = <1>;
    };

    mtimer@200bff8 {
        compatible = "riscv,aclint-mtimer";
        reg = <0 0x0200bff8 0 8>, <0 0x02004000 0 8>;
        interrupts-extended = <&cpu_intc 7>;
    };

    cpus {
        #address-cells = <1>;
        #size-cells = <0>;
        timebase-frequency = <1000000>;

        cpu@0 {
            device_type = "cpu";
            compatible = "riscv";
            reg = <0>;
            status = "okay";
            riscv,isa = "rv64ima";
            mmu-type = "riscv,sv39";

            cpu_intc: interrupt-controller {
                compatible = "riscv,cpu-intc";
                interrupt-controller;
                #interrupt-cells = <1>;
                #address-cells = <0>;
            };
        };
    };

    memory@80000000 {
        device_type = "memory";
        reg = <0 0x80000000 0 0x08000000>;
    };
};
