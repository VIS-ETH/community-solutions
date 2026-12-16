import {
  Button,
  type MantineTransition,
  Title,
  Transition,
} from "@mantine/core";
import React, { CSSProperties } from "react";
import { IconArrowRight, IconX } from "@tabler/icons-react";
import { clsx } from "clsx";
import classes from "./panel-left.module.css";

interface PanelProps {
  header: string;
  isOpen: boolean;
  toggle: () => void;
  iconPadding?: CSSProperties["padding"];
  buttonText?: string;
  children?: React.ReactNode;
}

const duration = 500;

const slideFromLeft: MantineTransition = {
  in: { transform: "translate(0)" },
  out: { transform: "translate(-100%)" },
  transitionProperty: "transform",
};

const Panel: React.FC<PanelProps> = ({
  header,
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
              <IconArrowRight style={{ height: "24px", width: "24px" }} />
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
        transition={slideFromLeft}
        duration={duration}
      >
        {styles => (
          <div className={classes.panel} style={styles}>
            <div className={classes.modalWrapper}>
              <div className={clsx("modal-content", classes.modal)}>
                <Title>{header}</Title>
                {children}
              </div>
            </div>
            <div
              className={classes.iconContainer}
              style={{ padding: iconPadding }}
            >
              <Button
                size="lg"
                className={classes.closeButton}
                onClick={toggle}
                leftSection={
                  <IconX style={{ height: "24px", width: "24px" }} />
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
        )}
      </Transition>
    </>
  );
};
export default Panel;
