import { Button, type MantineTransition, Transition } from "@mantine/core";
import React, { CSSProperties } from "react";
import { IconArrowLeft, IconX } from "@tabler/icons-react";
import { clsx } from "clsx";
import classes from "./panel.module.css";

interface PanelProps {
  isOpen: boolean;
  toggle: () => void;
  iconPadding?: CSSProperties["padding"];
  buttonText?: string;
  children?: React.ReactNode;
}

const duration = 500;

const slideFromRight: MantineTransition = {
  in: { transform: "translate(0)" },
  out: { transform: "translate(100%)" },
  transitionProperty: "transform",
};

const Panel: React.FC<PanelProps> = ({
  children,
  isOpen,
  toggle,
  iconPadding = "1em 0",
  buttonText,
}) => {
  return (
    <>
      <div className={classes.panel}>
        <div className={classes.iconContainer} style={{ padding: iconPadding }}>
          <Button
            size="lg"
            className={classes.closeButton}
            onClick={toggle}
            leftSection={
              <IconArrowLeft style={{ height: "24px", width: "24px" }} />
            }
          >
            {buttonText && (
              <div>
                <small>{buttonText}</small>
              </div>
            )}
          </Button>
        </div>
      </div>
      <Transition
        mounted={isOpen}
        transition={slideFromRight}
        duration={duration}
      >
        {styles => (
          <div className={classes.panel} style={styles}>
            <div
              className={classes.iconContainer}
              style={{ padding: iconPadding }}
            >
              <Button
                size="lg"
                className={classes.closeButton}
                onClick={toggle}
              >
                <IconX style={{ height: "24px", width: "24px" }} />
                {buttonText && (
                  <div>
                    <small>{buttonText}</small>
                  </div>
                )}
              </Button>
            </div>
            <div className={classes.modalWrapper}>
              <div className={clsx("modal-content", classes.modal)}>
                {children}
              </div>
            </div>
          </div>
        )}
      </Transition>
    </>
  );
};
export default Panel;
